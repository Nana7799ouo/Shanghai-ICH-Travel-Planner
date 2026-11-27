# Data and attribution

This repository contains the application data needed to initialize a fresh local instance, not the team's coursework submission archive.

- Hotel/venue coordinates and stable IDs: bundled `demo/data/source/hotels_clean.csv` and `venues_clean.csv`, with byte-level hashes and counts in `final_address_version.json`. Original snapshots have 234 hotels and 130 venues. The retirement and identity-update registries are applied on startup, so active counts/names may differ. Coordinates are source-derived; consult recorded precision before exact distance analysis.
- Map source: `ShangHai_Browser.geolibre.json`, checked against `source_assets.json`; runtime maps are regenerated locally.
- Cultural knowledge: short attributed extracts, factual summaries and source records under `knowledge_raw`, `knowledge_processed`, and the knowledge seed folder. Records retain source URLs, publishers and available dates. A heritage protection organization is not automatically a publicly visitable venue. Historical associations and events do not establish current activities.
- Operations knowledge: source/as-of visitor information and translated material, including admissions, opening/booking descriptions and public institutional contact information. Confirm time-sensitive details with the venue. No local user accounts or request histories are included.
- Category images: credits, source URLs and recorded license links are in `demo/data/category_images.json`. These are category illustrations, not photographs of every listed venue.
- English translations supplement the original Chinese source data; inspect the original source when accuracy matters.

Third-party text, data, images and map services remain subject to their respective rights and terms. Public visibility of this coursework repository does not grant a blanket license to third-party content. Use source links to consult originals; preserve attribution and do not treat this package as permission for unrestricted commercial reuse. Model weights and generated vector indexes are not redistributed. npm/Python dependency licenses remain with their publishers.

The release excludes weekly logs, checkpoint/final reports, member evidence, student details, user/session/analytics databases, local credentials, videos, archives and original private Git history. Runtime prompt templates are included because the program reads them.
