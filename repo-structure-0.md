kenya-open-data-lakehouse/
├── README.md
├── LICENSE                  # MIT or Apache-2.0 (code only; data has its own licenses)
├── Makefile
├── pyproject.toml
├── .gitignore
├── .env.example
├── docs/
│   ├── decisions/           # ADRs: 0001-use-uv.md, 0002-layer-contracts.md ...
│   └── data-sources/        # one md per source: URL, license, attribution, caveats
├── configs/
│   └── datasets/            # one YAML per dataset
├── data_contracts/          # schema + quality rules per dataset (YAML); replaces schemas/
├── src/kenya_lakehouse/
│   ├── common/              # settings, logging, paths, hashing
│   ├── ingestion/
│   └── metadata/            # run manifests
├── tests/
│   ├── unit/
│   └── data/                # small synthetic fixtures
└── .github/workflows/ci.yml
