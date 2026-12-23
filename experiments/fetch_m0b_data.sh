#!/bin/bash
# Download raw generated MP-20 samples (Kazeev et al., figshare 10.6084/m9.figshare.29145101.v6; licence field empty:
# local research use only, do not redistribute). Each file < 10 MB. Mapping id -> path from the figshare API field
# "folder_structure".
set -e
G=${1:-data/wyformer_figshare}
for pair in DiffCSP:65498733 DiffCSPpp:65498781 MatterGen:65498772 SymmCD:65498709 CrystalFormer:65498616 \
            WyFormer_DiffCSPpp:65498763 MiAD:65498802 split_test:65498655; do
  n=${pair%%:*}; id=${pair##*:}; mkdir -p "$G/$n"
  curl -s -L -m 300 -A "lit-scan/1.0" -o "$G/$n/data.csv.gz" "https://ndownloader.figshare.com/files/$id"
  echo "$n $(stat -c %s "$G/$n/data.csv.gz") bytes"
done
