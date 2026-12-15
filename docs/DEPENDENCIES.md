# Dependencies and licences

Rule (D13): our code is Apache 2.0; dependencies must be permissive (MIT, BSD, Apache, PSF, ISC, MPL);
no AGPL (e.g. do NOT use PyMuPDF). Check a library's licence BEFORE adding it.
Exact versions: `requirements-lock.txt` (regenerate with `pip freeze > requirements-lock.txt`).

Last updated: 2026-11-14

## Python
| Item | Version | Note |
|---|---|---|
| Python | 3.11.2 (development laptop) | Review machine is Ubuntu 24.04 (default Python 3.12). **Test on 3.12 before the final run** |

## Runtime libraries (needed by the solution)
| Library | Version | Licence | Used for |
|---|---|---|---|
| lxml | 6.1.3 | BSD-3-Clause | Reading ODS spreadsheets (stored and displayed values) |
| numpy | 2.4.6 | BSD-3-Clause (+ 0BSD, MIT, Zlib, CC0 parts) | Numbers, arrays |
| openpyxl | 3.1.5 | MIT | Reading XLSX spreadsheets |
| et_xmlfile | 2.0.0 | MIT | (needed by openpyxl) |
| pyproj | 3.7.2 | MIT (bundles PROJ: MIT) | Coordinate systems |
| shapely | 2.2.0 | BSD-3-Clause (**bundles GEOS: LGPL-2.1**, see note) | Geometry |
| laspy | 2.7.0 | BSD-2-Clause | LiDAR .laz files (from S8) |
| lazrs | 0.8.2 | MIT | LAZ decompression for laspy |
| rasterio | 1.4.4 | BSD (bundles GDAL: MIT/X) | Raster .tif files (from S8) |
| affine, attrs, certifi, click, click-plugins, cligj, pyparsing | see lock file | BSD / MIT / MPL-2.0 (certifi) | (needed by rasterio) |
| pypdf | 7.2.0 | BSD-3-Clause | Reading PDF guides and dictionaries into numbered passages for the judge (added 4 Dec) |

## Development-only libraries (not needed at review)
| Library | Version | Licence | Used for |
|---|---|---|---|
| pytest | 9.2.0 | MIT | Tests |
| pandas | 3.1.1 | BSD-3-Clause | Exploring data in `explore/` |
| odfpy | 1.4.1 | Apache 2.0 / GPL / LGPL (choose one: we use it under **Apache 2.0**) | Lets pandas open .ods files |
| ipykernel, ipython, jupyter_client, jupyter_core, tornado, pyzmq and helpers | see lock file | BSD / MIT / Apache 2.0 / ISC / PSF | Running notebooks |

## System tools (installed outside Python)
| Tool | Version | Licence | Used for | Note |
|---|---|---|---|---|
| Poppler (`pdftotext`, `pdftoppm`) | 22.12.0 | GPL | PDF text and page images | Run as a separate program, not linked. Allowed by Zindi staff (OCR thread 35911) |
| Tesseract | 5.5.4 | Apache 2.0 | OCR of scanned pages | Allowed by Zindi staff. Not yet installed in the project (only tested in a scratch environment) |
| Ollama | — | MIT | Running models locally for smoke tests | Development only |

## Models
| Model | Licence | Status |
|---|---|---|
| EmbeddingGemma 2 (text part 270M) | Apache 2.0 | Likely embedder (non-generative); to confirm by our retrieval eval |
| all-MiniLM-L6-v2 | Apache 2.0 | Backup embedder (English only) |
| Qwen3.5-2B, SmolLM3-3B, Granite 4.0 Micro | Apache 2.0 (verify each LICENSE file before use) | Candidates for the one generative model (bake-off) |
| ~~Qwen2.5-3B~~ | Qwen Research Licence (non-commercial) | **Excluded**, practice only |

## Open licence items (O5)
- **GEOS (LGPL-2.1)** inside shapely: used through linking, not modified; likely fine; confirm with organisers before release.
- **ODbL data** (Helsinki graph, SNCF): share-alike for published databases. We never commit Test-derived indexes (D11), so we never publish one.
