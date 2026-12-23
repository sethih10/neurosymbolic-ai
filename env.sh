# source env.sh   (Python for this folder: python-pytorch module + a venv with pymatgen, smact, python-sat)
export NS_ROOT=/scratch/project_2001912/sethih1/extra-projects/nii-graph/neurosymboli-ai
module load python-pytorch/2.13 >/dev/null 2>&1
source $NS_ROOT/env/bin/activate
export MPLBACKEND=agg
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4   # shared login node
export TORCH_DISABLE_NATIVE_JIT=1
