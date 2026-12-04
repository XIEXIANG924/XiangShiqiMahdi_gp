# Data sources and local audit

## Rome Taxi

The dataset is Bracciale, Bonola, Loreti, Bianchi, Amici and Rabuffi, CRAWDAD roma/taxi, original release 2014-07-17, hosted by IEEE DataPort. Use the [dataset landing page](https://ieee-dataport.org/open-access/crawdad-romataxi), [DOI](https://doi.org/10.15783/C7QC7M) and [archived trace set description](https://crawdad.org/~crawdadarchive/roma/taxi/20140717/taxicabs/index.html).

Obtain `taxi_february.tar.gz` and the accompanying `roma-taxi-readme.txt` from the provider. If automatic retrieval is unavailable, download them through the source and extract the archive to a directory outside the clone. Point `GPSREFINE_DATA_DIR` to that directory. The lead's local dataset directory is the sibling `../data/`.

| File | Local observation |
|---|---|
| `roma-taxi-readme.txt` | 1,674 bytes. Provider provenance, citation and privacy notice. It does not specify the column layout, WKT axis order, coordinate datum or a redistribution license. |
| `taxi_february.tar.gz` | 392,522,142 bytes. Archive has one member, `taxi_february.txt`. |
| `taxi_february.txt` | 1,608,435,716 bytes. Streaming SHA-256 matched the decompressed archive member byte-for-byte: `ea282cd631b66ebbb79680939293956301be769282c9c02d0d989ecdf53e0cc1`. |

On 2026-12-04 a bounded read of the first 1,024 lines found three ASCII semicolon-separated fields matching an integer-like vehicle ID, offset-aware timestamp with fractional seconds, and `POINT(first second)`. The sample recorded `+01:00`. The first coordinate was 41.77583 to 41.96721 and the second 12.23546 to 12.60187, which is consistent with **latitude first, longitude second** for Rome. Preserve the ID string and offset, normalize time to UTC and construct canonical WGS84 geometry as longitude, latitude. The raw sample does not specify a datum. WGS84 normalization is an engineering assumption to document and confirm with source metadata if available. Whole-file encoding, coordinate ranges, temporal offsets, completeness and record counts were not audited. The full digest was streamed for file equivalence.

The nearby `archive.zip` contains `taxi_data_subset.csv` and is a separate, unverified derivative. It is not a substitute for raw-format checks or a representative sample.

## Permission and privacy

The local notice requires responsible use, acknowledgement and protection of people whose records are captured. It prohibits attempts to infer identities and disclosing sensitive personal information. A public redistribution grant for the raw data has not been verified. Keep raw traces, subsets and identifying derivatives out of the public repository. Use invented fixtures in tests and review aggregates and notebook outputs for disclosure before publication. Cite the dataset and DOI in reports and presentations.

## Roads

Use OpenStreetMap roads under the ODbL and record the acquisition source, date or snapshot version, extent, filters, directed network construction and CRS. Credit © OpenStreetMap contributors in the notebook and map exports. Keep network caches outside Git until their distribution conditions are reviewed. A later road snapshot can differ from roads used in 2014, so network disagreements and residuals need that context. See [OpenStreetMap copyright and licence](https://www.openstreetmap.org/copyright).
