"""3D RT Dose comparison. Validate locally before clinical use."""
import argparse
import csv
import json
from pathlib import Path
from importlib.metadata import version
import numpy as np
import pydicom
import pymedphys
from scipy.interpolate import RegularGridInterpolator
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def read_dose(path):
    ds = pydicom.dcmread(path)
    if ds.Modality != 'RTDOSE' or ds.DoseUnits != 'GY' or ds.DoseType != 'PHYSICAL':
        raise ValueError('Expected physical RT Dose in Gy')
    # Deliberately restrict this prototype to standard axial grids.
    if not np.allclose(ds.ImageOrientationPatient, [1,0,0,0,1,0], atol=1e-6):
        print(f"Warning: Nonstandard orientation:" f"{ds.ImageOrientationPatient}")
    axes, dose = pymedphys.dicom.zyx_and_dose_from_dataset(ds)
    axes = [np.asarray(a, dtype=float) for a in axes]
    dose = np.asarray(dose, dtype=float)
    # convert descending axes to ascending
    for i in range(3):
        if axes[i][0]> axes[i][-1]:
            axes[i] = axes[i][::-1]
            dose = np.flip(dose, axis=i)
    axes = tuple(axes)

    if dose.shape != tuple(len(a) for a in axes):
        raise ValueError("Dose grid shape mismatch") 

    if any(len(a)<2 or np.any(np.diff(a)<=0) for a in axes):
        raise ValueError('Unable to create ascending coordinate axes')

    if not np.isfinite(dose).all() or np.any(dose<0):
        raise ValueError('Invalid dose values')
    return ds, axes, dose


def compare(reference, evaluation, output, criteria, cutoff, local):
    r, ar, dr = read_dose(reference)
    e, ae, de = read_dose(evaluation)
    if not getattr(r,'FrameOfReferenceUID',None) or r.FrameOfReferenceUID != getattr(e,'FrameOfReferenceUID',None):
        print('Warning: Frame of reference mismatch')
    if r.DoseSummationType != e.DoseSummationType:
        raise ValueError('Dose summation types differ')
    norm = float(dr.max())
    if norm <= 0 or de.max() <= 0:
        raise ValueError('Empty dose distribution')
    eligible = dr >= norm*cutoff/100
    # Require every eligible reference location to be inside evaluation grid.
    outside = np.zeros(dr.shape, dtype=bool)
    for i,(a,b) in enumerate(zip(ar,ae)):
        shape = [1,1,1]; shape[i] = len(a)
        outside |= ((a < b[0]) | (a > b[-1])).reshape(shape)
    if np.any(eligible & outside):
        raise ValueError(f'{np.count_nonzero(eligible & outside)} eligible reference voxels outside evaluation grid')
    patient_id = Path(reference).parent.name
    output = output / patient_id
    output.mkdir(parents=True,exist_ok=True)
    interp = RegularGridInterpolator(ae,de,bounds_error=False,fill_value=np.nan)
    z = int(np.unravel_index(np.argmax(dr),dr.shape)[0])
    yy,xx = np.meshgrid(ar[1],ar[2],indexing='ij')
    ev_slice = interp(np.stack([np.full_like(yy,ar[0][z]),yy,xx],axis=-1))
    diff = ev_slice-dr[z]
    rows=[]
    np.savez_compressed(output/'dose_grids.npz', reference=dr,evaluation=de,z_ref=ar[0],y_ref=ar[1],x_ref=ar[2],z_eval=ae[0],y_eval=ae[1],x_eval=ae[2])
    for dd,dta in criteria:
        gamma = pymedphys.gamma(ar,dr,ae,de,dose_percent_threshold=dd,distance_mm_threshold=dta,lower_percent_dose_cutoff=cutoff,interp_fraction=10,global_normalisation=norm,local_gamma=local)
        valid = eligible & np.isfinite(gamma)
        n = int(eligible.sum()); nv=int(valid.sum()); passed=int(np.count_nonzero(valid & (gamma<=1)))
        row=dict(dd_percent=dd,dta_mm=dta,eligible=n,finite=nv,missing=n-nv,passed=passed,failed=nv-passed,pass_rate_percent=100*passed/n,complete=(n==nv))
        rows.append(row)
        tag=f'{dd:g}pct_{dta:g}mm'
        np.save(output/f'gamma_{tag}.npy',gamma)
        fig,axs=plt.subplots(2,2,figsize=(11,9),constrained_layout=True)
        extent=[ar[2][0],ar[2][-1],ar[1][-1],ar[1][0]]
        lim=max(float(np.nanmax(np.abs(diff))),1e-6)
        for ax,data,title,cmap,vmin,vmax in zip(axs.flat,[dr[z],ev_slice,diff,gamma[z]],['Reference (Gy)','Evaluation (Gy)','Evaluation − reference (Gy)','3D gamma, axial slice'],['viridis','viridis','coolwarm','magma'],[0,0,-lim,0],[norm,norm,lim,2]):
            im=ax.imshow(data,extent=extent,cmap=cmap,vmin=vmin,vmax=vmax,aspect='equal'); ax.set_title(title); ax.set_xlabel('DICOM x (mm)'); ax.set_ylabel('DICOM y (mm)'); fig.colorbar(im,ax=ax,shrink=.75)
        fig.suptitle(f'{tag} | {row["pass_rate_percent"]:.2f}% of eligible voxels pass | z={ar[0][z]:.2f} mm')
        fig.savefig(output/f'comparison_{tag}.png',dpi=150); plt.close(fig)
        print(row)
    with (output/'summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    metadata=dict(reference_max_gy=norm,evaluation_max_gy=float(de.max()),cutoff_percent=cutoff,local_gamma=local,interp_fraction=10,reference_shape=dr.shape,evaluation_shape=de.shape,reference_axes_mm=[{'min':float(a[0]),'max':float(a[-1]),'spacing_min':float(np.diff(a).min()),'spacing_max':float(np.diff(a).max())} for a in ar],evaluation_axes_mm=[{'min':float(a[0]),'max':float(a[-1]),'spacing_min':float(np.diff(a).min()),'spacing_max':float(np.diff(a).max())} for a in ae],versions={p:version(p) for p in ['pymedphys','pydicom','numpy','scipy','matplotlib']})
    (output/'metadata.json').write_text(json.dumps(metadata,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference'); p.add_argument('evaluation'); p.add_argument('--output',type=Path,default=Path('gamma_results'))
    p.add_argument('--criteria',nargs='+',default=['3:2','2:2','1:1'],help='Dose percent:DTA mm')
    p.add_argument('--cutoff',type=float,default=10); p.add_argument('--local',action='store_true')
    a=p.parse_args(); criteria=[tuple(map(float,s.split(':'))) for s in a.criteria]
    if not 0<a.cutoff<=100 or any(len(c)!=2 or not all(np.isfinite(x) and x>0 for x in c) for c in criteria): p.error('Invalid criteria or cutoff')
    compare(a.reference,a.evaluation,a.output,criteria,a.cutoff,a.local)
