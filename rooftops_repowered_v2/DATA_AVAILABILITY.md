# Dataset availability in this branch

The `sindhu/` directory contains the reorganised V2 workspace and its available small datasets. `20261202/breno_pipeline/` contains the current Breno-based development, synthetic demand examples and research outputs. Research scenarios are labelled hypothetical and are not site measurements.

The following local source files exceed GitHub's 100 MB per-file limit and are not in this branch:

| Local path, relative to `sindhu/` | Approximate size |
| --- | ---: |
| `datasets/raw/building_data_genome_2/electricity_cleaned.csv` | 175 MB |
| `datasets/raw/catalonia_energy_certificates/energy_certificates_catalonia.csv` | 755 MB |
| `datasets/raw/goiener/imp-in.tzst` | 556 MB |
| `datasets/raw/roof_capacity/A160/lidar/lidar-territorial-full1km432583.laz` | 303 MB |

The separately extracted `datasets/raw/goiener/imp-in/` directory (around 15,000 individual meter files, 4.4 GiB) is also not included; it is an extraction of the source archive, not a model output. GoiEner metadata and derived synthetic profiles are included. The public source can be obtained from [Zenodo record 7362094](https://zenodo.org/records/7362094); consult the dataset source register and README files under `sindhu/datasets/` for the other download links, formats and provenance. The existing top-level `datasets/` folder is an earlier copy and is retained for compatibility.

The repeated-year A160 comparison is a software integration demonstration. Its evaluation data repeats the planning data and is not independent validation or an investment recommendation.
