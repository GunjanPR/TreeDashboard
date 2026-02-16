# iTextMine Workflow: Detailed Documentation

**Version:** Updated from source document (06/05/2023).  
**Source:** iTextmine workflow – Medline/PMC raw text download, parse, and run text mining tools.

This document describes each stage of the iTextMine pipeline: inputs, outputs, commands, and what happens in code. All paths refer to the server **hershey.dbi.udel.edu** unless noted. SSH to hershey (credentials as agreed); consider using SSH keys.

---

## Table of Contents

1. [Overview](#1-overview)
2. [Prerequisites](#2-prerequisites)
3. [Medline Pipeline](#3-medline-pipeline)
4. [PMC Pipeline](#4-pmc-pipeline)
5. [Pubtator](#5-pubtator)
6. [Disease Ontology](#6-disease-ontology)
7. [UniProt](#7-uniprot)
8. [Doc-Set Retrieval (RLIMS-P, Mirtex, eGARD, pGenN)](#8-doc-set-retrieval-rlims-p-mirtex-egard-pgenn)
9. [Pipeline Execution (Process + Postprocess)](#9-pipeline-execution-process--postprocess)
10. [Summary and Production](#10-summary-and-production)
11. [Backup and Restore](#11-backup-and-restore)
12. [Download Page Exports](#12-download-page-exports)
13. [One-Time Setup](#13-one-time-setup)
14. [High-Level Flow Diagram](#14-high-level-flow-diagram)
15. [Path Verification (Server)](#15-path-verification-server)

---

## 1. Overview

### Servers and roles

| Host | Role |
|------|------|
| **hershey.dbi.udel.edu** | Primary: scripts, corpus data, sentence-split server, pipeline runs. Data root: `/data/textminingdata`. Project root: `/home/jcowart/projects/textmine_raw_parse`. |
| **beadle.dbi.udel.edu** | MongoDB: `medline_current`, `pmc_current`, `pubtator`, `rlims`, `efip`, `mirtex`, `egard`, `pgenn`, `summary`, `doid`, `uniprot`, `emind`, `covid19`. |
| **tatum.dbi.udel.edu** | Restore target for production; copy from beadle dump. |

### Main paths on hershey

- **Data root:** `/data/textminingdata`
- **Project root:** `/home/jcowart/projects/textmine_raw_parse`
- **Corpus:** `/data/textminingdata/corpus/` (medline, pmc subdirs)
- **Pipeline scripts:** `/opt/textmining/pipeline_scripts/` (process/postprocess shell scripts)

**Path note:** The source document once referred to `/data/textmining/corpus/prep_pmc.sh`; the rest of the workflow uses `/data/textminingdata/`. Use `/data/textminingdata/corpus/` and verify presence of `prep_pmc.sh` there (or under the path you use for PMC).

---

## 2. Prerequisites

### Sentence-split server (BLLIP/Stanford)

Must be running before Medline/PMC sentence-split steps.

**Step: Start NLP server**

| Item | Detail |
|------|--------|
| **Command(s)** | `cd /home/jcowart/projects/textmine_raw_parse`<br>`source venv/bin/activate`<br>`export LD_LIBRARY_PATH=~/projects/textmine_raw_parse/venv/lib`<br>`cd nlputils/server/nlpserver/`<br>`sh run.sh 3.8.0 8900 8902` |
| **Inputs** | None (server start). |
| **Outputs** | Server listening on ports 8900 (Stanford), 8901 (BLLIP), 8902. |
| **What happens in code** | `run.sh` starts the Stanford CoreNLP and BLLIP sentence-splitting services used by `split_sentence.py`. |
| **Notes** | Alternatively use the Dockerized server on hershey. Env: `BLLIP_PORT=8901`, `STANFORD_VERSION=3.8.0`, `STANFORD_PORT=8900`, `VISUAL_PORT=5000`. |

### Other prerequisites

- Large disk space for corpus (Medline baseline/updates and PMC oa_bulk).
- MongoDB reachable at beadle (tunnel from hershey if needed: `nohup ssh -f -N -L 27017:localhost:27017 beadle.dbi.udel.edu`).

---

## 3. Medline Pipeline

Medline automation (except MongoDB import) is in **`/data/textminingdata/corpus/prep_medline.sh`** on hershey.

### 3.1 Medline – File download

| Item | Detail |
|------|--------|
| **Step name** | Medline FTP download (baseline or updatefiles). |
| **Command(s)** | `cd /data/textminingdata/corpus`<br>`mkdir medline/2024baseline`<br>`cd medline/2024baseline`<br>Then either:<br>**Annual baseline:** `wget -m ftp://ftp.ncbi.nlm.nih.gov/pubmed/baseline`<br>**Update files:** `wget -m ftp://ftp.ncbi.nlm.nih.gov/pubmed/updatefiles/` |
| **Inputs** | None (remote FTP). |
| **Outputs** | Local mirror under `medline/2024baseline/` (e.g. `ftp.ncbi.nlm.nih.gov/pubmed/...`). |
| **What happens in code** | `wget -m` mirrors the FTP tree (baseline or incremental updates). |
| **Notes** | Needs large disk space. |

### 3.2 Medline – Run text parser (XML → JSON)

| Item | Detail |
|------|--------|
| **Step name** | Parse Medline XML to JSON. |
| **Command(s)** | `cd /home/jcowart/projects/textmine_raw_parse`<br>`source venv/bin/activate`<br>`python text-parser/parse_medline_xpath.py /data/textminingdata/corpus/ medline/2024baseline /ftp.ncbi.nlm.nih.gov/pubmed/updatefiles/ /data/textminingdata/corpus/ medline/2024baseline`<br>(adjust paths for baseline vs updatefiles) |
| **Inputs** | Directory containing Medline XML (e.g. under `medline/2024baseline/` with FTP mirror path), and output base path. |
| **Outputs** | `medline.json` in the output directory (e.g. `/data/textminingdata/corpus/medline/2024baseline/medline.json`). |
| **What happens in code** | `parse_medline_xpath.py` reads Medline XML (XPath), extracts article metadata and text, and writes one JSON file per run. |
| **Notes** | Oct update reported &lt; 2 hours; ~12.5M records. |

### 3.3 Medline – Sentence split

| Item | Detail |
|------|--------|
| **Step name** | Sentence splitting (requires NLP server). |
| **Command(s)** | `cd /home/jcowart/projects/textmine_raw_parse/text-parser`<br>`export PYTHONPATH=/home/jcowart/projects/textmine_raw_parse/nlputils/`<br>`export LD_LIBRARY_PATH=/home/jcowart/projects/textmine_raw_parse/venv/lib`<br>`python split_sentence.py /data/textminingdata/corpus/ medline/2024baseline /medline.json /data/textminingdata/corpus/ medline/2024baseline /medline.parsed.split.json yes`<br>(arguments: input base, input path parts, input filename, output base, output path parts, output filename, and a flag e.g. yes) |
| **Inputs** | `medline.json` (from parser); NLP server on 8900/8901/8902 (change IP to localhost in script if needed). |
| **Outputs** | `medline.parsed.split.json` in the given output directory. |
| **What happens in code** | `split_sentence.py` sends text to the BLLIP/Stanford server and writes JSON with sentence boundaries. |
| **Notes** | Example: started Monday 09:22, finished Tuesday 02:35 (~17 hours); May 2020 ~3.28M lines. |

### 3.4 Medline – Lucene index

| Item | Detail |
|------|--------|
| **Step name** | Build Lucene index for Medline. |
| **Command(s)** | `mkdir /data/textminingdata/corpus/medline/2025baseline/index` (if missing)<br>`python text-indexing/index/index_medline.py /data/textminingdata/corpus/medline/2025baseline/medline.parsed.split.json /data/textminingdata/corpus/medline/2025baseline/index`<br>(For 2024baseline use the same pattern with medline/2024baseline paths) |
| **Inputs** | `medline.parsed.split.json`; path to index output directory. |
| **Outputs** | Lucene index under `.../medline/2025baseline/index` (or 2024baseline if building that). |
| **What happens in code** | `index_medline.py` reads the split JSON and builds a Lucene index for search (used later by RLIMS-P, Mirtex, etc.). |
| **Notes** | Dec 2025: Indexed 310,265,208 documents. Uses Python 2.7 + pylucene; see one-time setup. Before next steps, backup beadle (see "Backup of all data in beadle" in this document). |

### 3.5 Medline – MongoDB import

| Item | Detail |
|------|--------|
| **Step name** | Import split JSON into MongoDB and create index. |
| **Command(s)** | **New DB:** From mongo shell (type `mongo` from command line):<br>`use medline_current`<br>`db.dropDatabase()`<br>`quit()`<br>Then:<br>`mongoimport --host beadle.dbi.udel.edu --db medline_current --collection text /data/textminingdata/corpus/medline/2024baseline/medline.parsed.split.json`<br>`mongo --host beadle.dbi.udel.edu --eval 'db.text.createIndex( { docId : 1 }, { unique: true } )' medline_current`<br>**Existing DB (update):**<br>`time mongoimport --host beadle.dbi.udel.edu --db medline_current --collection text /data/textminingdata/corpus/medline/2024baseline/medline.parsed.split.json --upsert --upsertFields docId` (e.g. ~1.9 hours) |
| **Inputs** | `medline.parsed.split.json`. |
| **Outputs** | MongoDB `medline_current.text` on beadle; unique index on `docId`. |
| **What happens in code** | `mongoimport` loads JSON lines into `text`; index enables fast lookup by `docId`. |
| **Notes** | Do not use upsert on a new DB (insert mode is fine for empty DB). Backup beadle before major imports (see "Backup of all data in beadle" in this document). |

---

## 4. PMC Pipeline

PMC automation (except MongoDB import) is described in the doc; script reference: **`/data/textmining/corpus/prep_pmc.sh`** or **`/data/textminingdata/corpus/`** (see path note in Overview).

### 4.1 PMC – Download

| Item | Detail |
|------|--------|
| **Step name** | PMC OA bulk download. |
| **Command(s)** | `cd /data/textminingdata/corpus`<br>`mkdir pmc/2024baseline`<br>`cd pmc/2024baseline`<br>`wget -m ftp://ftp.ncbi.nlm.nih.gov/pub/pmc/oa_bulk/` |
| **Inputs** | None (FTP). |
| **Outputs** | Local mirror of `oa_bulk` under `pmc/2024baseline/`. |
| **What happens in code** | Mirror of PMC Open Access bulk XML. |
| **Notes** | Large disk space required. |

### 4.2 PMC – Parse to JSON

| Item | Detail |
|------|--------|
| **Step name** | Parse PMC XML to JSON. |
| **Command(s)** | `cd /home/jcowart/projects/textmine_raw_parse`<br>`source venv/bin/activate`<br>`ln -s -t /data/textminingdata/corpus/pmc/2024baseline/ pmc_all.json` (or run parser to produce it)<br>`cd /data/textminingdata/corpus/pmc/2024baseline`<br>`python /home/jcowart/projects/textmine_raw_parse/text-parser/parse_pmc_xml.py ftp.ncbi.nlm.nih.gov/pub/pmc/oa_bulk/ .`<br>`mv result.json pmc_all.json` |
| **Inputs** | Local mirror of `ftp.ncbi.nlm.nih.gov/pub/pmc/oa_bulk/`; current directory as output. |
| **Outputs** | `result.json` then renamed to `pmc_all.json` in that directory. |
| **What happens in code** | `parse_pmc_xml.py` walks PMC XML and produces a single JSON file of articles. |
| **Notes** | Started 12:08 (example run). |

### 4.3 PMC – Filter (update mode only)

| Item | Detail |
|------|--------|
| **Step name** | Filter to PMCIDs not already in MongoDB. |
| **Command(s)** | From corpus/pmc/2024baseline (and folder from “last time” for existing pmcids): `mongoexport --db pmc --collection text --fields pmcid --type csv --noHeaderLine --out temp`<br>`cat temp | sort | uniq > old_pmcids.txt`<br>`rm temp`<br>Then:<br>`cd /home/jcowart/projects/textmine_raw_parse`<br>`python text-parser/filter_pmc.py /data/textminingdata/corpus/pmc/2024baseline/ old_pmcids.txt /data/textminingdata/corpus/pmc/2024baseline/pmc_all.json /data/textminingdata/corpus/pmc/2024baseline/pmc.json` |
| **Inputs** | `old_pmcids.txt` (existing pmcids from mongoexport), `pmc_all.json`. |
| **Outputs** | `pmc.json` (subset of articles not in `old_pmcids.txt`). |
| **What happens in code** | `filter_pmc.py` reads the list of existing pmcids and the full JSON, and writes only records whose pmcid is not in that list. |
| **Notes** | Follow script comments for update mode. |

### 4.4 PMC – Sentence split

| Item | Detail |
|------|--------|
| **Step name** | Sentence splitting for PMC. |
| **Command(s)** | `cd /home/jcowart/projects/textmine_raw_parse/text-parser`<br>`export PYTHONPATH=.../nlputils/`<br>`export LD_LIBRARY_PATH=~/projects/textmine_raw_parse/venv/lib`<br>`nohup python /home/jcowart/projects/textmine_raw_parse/nlputils/split_sentence.py /data/textminingdata/corpus/pmc/2024baseline/pmc.json /data/textminingdata/corpus/pmc/2024baseline/pmc.parsed.split.json yes &` |
| **Inputs** | `pmc.json` (or `pmc_all.json` if no filter); NLP server. |
| **Outputs** | `pmc.parsed.split.json`. |
| **What happens in code** | Same sentence-split pipeline as Medline, writing per-document split JSON. |
| **Notes** | Manju note: use Python 2.7 env and pylucene for indexing; e.g. `conda activate /home/manjua/miniconda3_v1/envs/tm-py2`, set `PYTHONPATH` for pylucene 6.4.1. |

### 4.5 PMC – Lucene index

| Item | Detail |
|------|--------|
| **Step name** | Build Lucene index for PMC. |
| **Command(s)** | `mkdir /data/textminingdata/corpus/pmc/2024baseline/index`<br>`python text-indexing/index/index_pmc.py /data/textminingdata/corpus/pmc/2024baseline/pmc.parsed.split.json /data/textminingdata/corpus/pmc/2024baseline/index` |
| **Inputs** | `pmc.parsed.split.json`; index output directory. |
| **Outputs** | Lucene index under `.../pmc/2024baseline/index`. |
| **What happens in code** | `index_pmc.py` builds a Lucene index from the split PMC JSON. |

### 4.6 PMC – MongoDB import

| Item | Detail |
|------|--------|
| **Step name** | Import PMC split JSON into MongoDB and create indexes. |
| **Command(s)** | Mongo shell:<br>`use pmc_current`<br>`db.dropDatabase()`<br>`quit()`<br>Then:<br>`mongoimport --host beadle.dbi.udel.edu --db pmc_current --collection text /data/textminingdata/corpus/pmc/2024baseline/pmc.parsed.split.json`<br>`mongo --host beadle.dbi.udel.edu --eval "db.text.createIndex( { docId : 1 }, { unique: true })" pmc_current`<br>`mongo --host beadle.dbi.udel.edu --eval "db.text.createIndexes([{ pmid: 1}, {pmcid: 1}])" pmc_current`<br>For update: add `--upsert --upsertFields docId` to mongoimport |
| **Inputs** | `pmc.parsed.split.json`. |
| **Outputs** | `pmc_current.text` on beadle; indexes on `docId`, `pmid`, `pmcid`. |

---

## 5. Pubtator

Used in post-processing; run after Medline (and optionally PMC) import to MongoDB.

### 5.1 Pubtator – Download

| Item | Detail |
|------|--------|
| **Step name** | Download PubTator Central entity/offset file. |
| **Command(s)** | `mkdir /data/textminingdata/pubtator/`<br>Then either:<br>`wget -O /data/textminingdata/pubtator/medline.pubtator.gz ftp://ftp.ncbi.nlm.nih.gov/pub/lu/PubTatorCentral/bioconcepts2pubtatorcentral.offset.gz`<br>or (when folder restored):<br>`cd /data/textminingdata/pubtator/`<br>`wget -O medline.bioconcepts2pubtatorcentral.offset.gz https://ftp.ncbi.nlm.nih.gov/pub/lu/PubTatorCentral/bioconcepts2pubtatorcentral.offset.gz` |
| **Inputs** | None (NCBI FTP). |
| **Outputs** | Gzip file of PubTator Central offsets (e.g. `medline.pubtator.gz` or `medline.bioconcepts2pubtatorcentral.offset.gz`). |
| **Notes** | Ensure NLP server is running and Medline import to MongoDB is finished before alignment. |

### 5.2 Pubtator – API fetch (when offset file not available)

| Item | Detail |
|------|--------|
| **Step name** | Fetch annotations from PubTator API by PMID list. |
| **Command(s)** | `cd /opt/textmining` (or project root)<br>Double-check `normal_pmids.txt` for duplicates (created by prep_medline.sh)<br>Then:<br>`nohup python mongo-script/pubtator/pubtator_api_fetch.py /data/textminingdata/corpus/medline/2024baseline/normal_pmids.txt /data/textminingdata/pubtator/medline.pubtator.2024baseline.txt > medline_pubtator_api_fetch.log &` |
| **Inputs** | `normal_pmids.txt` (one PMID per line). |
| **Outputs** | `medline.pubtator.2024baseline.txt` (or similar). |
| **What happens in code** | `pubtator_api_fetch.py` queries the PubTator API for each PMID and writes annotation text. Duplicates can be removed with a Perl script (e.g. get_uniq_docs.pl) if needed. |

### 5.3 Pubtator – Align entities

| Item | Detail |
|------|--------|
| **Step name** | Align PubTator entities to documents → aligned JSON. |
| **Command(s)** | `cd /opt/textmining/align`<br>`source venv/bin/activate`<br>`export PYTHONPATH=./readers/:./alignment/`<br>`nohup python /home/jcowart/projects/textmine_raw_parse/alignment/pubtator/align_entity.py /data/textminingdata/pubtator/medline.pubtator.2024baseline.txt /data/textminingdata/pubtator/medline.aligned.2024baseline.json > medline_pubtator_align_entity.log &`<br>(If using an offset gzip file instead of API output, use that file as first argument and the desired output path as second) |
| **Inputs** | PubTator file (API-fetch text or offset gzip). |
| **Outputs** | `medline.aligned.2024baseline.json` (or similar). |
| **What happens in code** | `align_entity.py` parses PubTator format and produces JSON with entity spans aligned to docId/text for loading into MongoDB. |
| **Notes** | Example line counts: 2021jan ~25.8M, 2021may ~3.7M, 2022jan ~26.4M, 2023jan ~28.2M. Double-check `normal_pmids.txt` for duplicates (created by prep_medline.sh). |

### 5.4 Pubtator – MongoDB import and index

| Item | Detail |
|------|--------|
| **Step name** | Import aligned JSON into MongoDB and create index. |
| **Command(s)** | `nohup mongoimport --host beadle.dbi.udel.edu --db pubtator --drop --collection medline.aligned --file /data/textminingdata/pubtator/medline.aligned.2024baseline.json > mongo_import_medline.aligned.2024baseline.log &`<br>`nohup mongo --host beadle.dbi.udel.edu --eval "db.medline.aligned.createIndex( { docId : 1 }, { unique: true })" pubtator > mongo_index_medline.aligned.2024baseline.log &` |
| **Inputs** | `medline.aligned.*.json`. |
| **Outputs** | `pubtator.medline.aligned` on beadle; unique index on `docId`. |

---

## 6. Disease Ontology

### 6.1 DO – Download and parse

| Item | Detail |
|------|--------|
| **Step name** | Download DO OBO and parse to JSON. |
| **Command(s)** | `cd /data/textminingdata/do/`<br>`mkdir do-2025baseline`<br>`cd do-2025baseline`<br>`wget https://raw.githubusercontent.com/DiseaseOntology/HumanDiseaseOntology/master/src/ontology/doid.obo`<br>Then:<br>`cd /home/jcowart/projects/textmine_raw_parse/mongo-script/disease-ontology`<br>`python oboparser.py /data/textminingdata/do/do-2025baseline/doid.obo`<br>`sh import.sh` |
| **Inputs** | `doid.obo`. |
| **Outputs** | Parsed output consumed by `import.sh`; MongoDB import (see import.sh). |
| **What happens in code** | `oboparser.py` parses the OBO file and produces structures for MongoDB; `import.sh` runs mongoimport (or equivalent) into the doid database on beadle. |
| **Notes** | Example import counts: 12526 (2020-05), 13294 (2021-06), 13355 (2022-01), 13688 (2023-03), 14492 (2025-11). |

---

## 7. UniProt

Document notes this was recreated from inference; paths may vary.

### 7.1 UniProt – Download and process

| Item | Detail |
|------|--------|
| **Step name** | Download idmapping and Swiss-Prot XML; extract and parse. |
| **Command(s)** | `cd /data/textminingdata/uniprot/`<br>`mkdir 2025baseline`<br>`cd 2025baseline`<br>`wget ftp://ftp.uniprot.org/pub/databases/uniprot/current_release/knowledgebase/idmapping/idmapping.dat.gz`<br>Then:<br>`pushd /opt/textmining/uniprot/`<br>`source ../MyVenv/bin/activate`<br>`popd`<br>`nohup python2 /opt/textmining/uniprot/extract_ac_to_entrez.py idmapping.dat.gz &`<br>`wget ftp://ftp.uniprot.org/.../uniprot_sprot.xml.gz`<br>`nohup python3 /opt/textmining/uniprot/parser.py uniprot_sprot.xml.gz > uniprot_sprot.json &`<br>`nohup mongoimport --host beadle.dbi.udel.edu --db uniprot --drop --collection entry --file uniprot_sprot.json > import_uniprot_sprot_json.log &` |
| **Inputs** | `idmapping.dat.gz`, `uniprot_sprot.xml.gz`. |
| **Outputs** | Extracted mapping; `uniprot_sprot.json`; MongoDB `uniprot.entry` on beadle. |
| **What happens in code** | `extract_ac_to_entrez.py` builds Accession–Entrez mapping; `parser.py` converts Swiss-Prot XML to JSON for mongoimport. |

---

## 8. Doc-Set Retrieval (RLIMS-P, Mirtex, eGARD, pGenN)

These steps build **doc_in.json** (and sometimes auxiliary files) used by the pipeline process scripts. Run from `/home/jcowart/projects/textmine_raw_parse` with `source venv/bin/activate` unless noted.

### 8.1 RLIMS-P – Medline

| Item | Detail |
|------|--------|
| **Step name** | Build RLIMS-P doc set for Medline. |
| **Command(s)** | `mkdir /data/textminingdata/rlims/medline2025baseline/`<br>`nohup python .../text-indexing/search/search_medline.py medline_current /data/textminingdata/corpus/medline/2025baseline/index rlims /data/textminingdata/rlims/medline2025baseline/doc_in.json > rlims_search_medline.log &` |
| **Inputs** | MongoDB `medline_current`, Lucene index at `.../medline/2025baseline/index`, corpus type “rlims”. |
| **Outputs** | `/data/textminingdata/rlims/medline2025baseline/doc_in.json`. |
| **What happens in code** | `search_medline.py` uses the Lucene index and RLIMS-P document list to output a JSON of documents to process (doc_in.json). |
| **Notes** | Example: 2025baseline index 310,265,208 docs, 412,069 matching. |

### 8.2 RLIMS-P – PMC

| Item | Detail |
|------|--------|
| **Step name** | Build RLIMS-P doc set for PMC. |
| **Command(s)** | `mkdir /data/textminingdata/rlims/pmc2025baseline`<br>`nohup python .../text-indexing/search/search_pmc.py pmc_current /data/textminingdata/corpus/pmc/2024baseline/index rlims /data/textminingdata/rlims/pmc2025baseline/doc_in.json > rlims_search_pmc.log &` |
| **Inputs** | MongoDB `pmc_current`, Lucene index for PMC, corpus “rlims”. |
| **Outputs** | `/data/textminingdata/rlims/pmc2025baseline/doc_in.json`. |
| **Notes** | Example: 2025baseline 323M+ docs, ~2.1M matching. |

### 8.3 Mirtex – Medline and PMC

| Item | Detail |
|------|--------|
| **Step name** | Build Mirtex doc sets. |
| **Command(s)** | Medline:<br>`mkdir /data/textminingdata/mirtex/medline2025baseline`<br>`nohup python .../text-indexing/search/search_medline.py medline_current /data/textminingdata/corpus/medline/2025baseline/index mirtex /data/textminingdata/mirtex/medline2025baseline/doc_in.json > mirtex_search_medline.log &`<br>PMC:<br>`mkdir /data/textminingdata/mirtex/pmc2025baseline/`<br>`nohup python text-indexing/search/search_pmc.py pmc_current /data/textminingdata/corpus/pmc/2025baseline/index mirtex /data/textminingdata/mirtex/pmc2025baseline/doc_in.json > mirtex_search_pmc_2025.log &` |
| **Inputs** | Same pattern as RLIMS-P but corpus “mirtex”. |
| **Outputs** | `.../mirtex/medline2025baseline/doc_in.json`, `.../mirtex/pmc2025baseline/doc_in.json`. |

### 8.4 eGARD – PMID list and retrieve

| Item | Detail |
|------|--------|
| **Step name** | Get PMID list (esearch) and build doc_in JSON. |
| **Command(s)** | `mkdir /data/textminingdata/egard/2024baseline`<br>`pushd /data/textminingdata/egard/2024baseline/`<br>Activate egard venv:<br>`cd /data/textminingdata/egard`<br>`source egard_venv/bin/activate`<br>Set `OUTPUT_DIR=/data/textminingdata/egard/2024baseline` in `esearch_pubmed.sh`, then run:<br>`nohup sh esearch_pubmed.sh > egard_esearch_pubmed.log &`<br>For 2024baseline (articles published in 2023): run `get_publication_year.py`, then:<br>`sort ... pubmed_result_all.txt > pubmed_result_all_sorted.txt`<br>`sort ... medline_2024.txt | uniq > medline_2024_sorted.txt`<br>`comm -12 ... pubmed_result_all_sorted.txt ... medline_2024_sorted.txt > egard_medline_2024.txt`<br>Then:<br>`nohup python /home/jcowart/projects/textmine_raw_parse/text-indexing/retrieve/retrieve_pmid.py /data/textminingdata/egard/2024baseline/egard_medline_2024.txt /data/textminingdata/egard/2024baseline/doc_in_3.json > retrieve_pmid_3.log &`<br>(Use the result of the previous output as input; update BASELINE_YEAR and paths in get_publication_year.py for other years) |
| **Inputs** | `esearch_pubmed.sh` output → `pubmed_result_all.txt`; `get_publication_year.py` and `medline_2024.txt` → `egard_medline_2024.txt`. |
| **Outputs** | `doc_in_3.json` (e.g. 13,788 records for 2024baseline). |
| **What happens in code** | `retrieve_pmid.py` takes a list of PMIDs and builds doc_in JSON from Medline data. `get_publication_year.py` filters PMIDs by publication year (e.g. 2023 for 2024baseline). |
| **Notes** | eGARD is Medline-only; update mode only. Ignore script warnings such as "Bad file descriptor" or "EMPTY RESULT SECOND ATTEMPT" when applicable. |

### 8.5 pGenN – PMID list and retrieve

| Item | Detail |
|------|--------|
| **Step name** | Plant-related PMID set and doc_in. |
| **Command(s)** | `mkdir /data/textminingdata/pgenn/2024baseline`<br>`pushd /data/textminingdata/pgenn/2024baseline/`<br>`export PATH="/home/jcowart/edirect:/home/jcowart/projects/textmine_raw_parse/venv/bin:$PATH"`<br>`cd /data/textminingdata/pgenn`<br>`source /data/textminingdata/egard/egard_venv/bin/activate`<br>Set `OUTPUT_DIR=/data/textminingdata/pgenn/2024baseline` in `esearch_pubmed.sh`<br>`nohup sh esearch_pubmed.sh > pgenn_esearch_pubmed.log &`<br>For update, export existing docIds from pgenn:<br>`mongo --host beadle.dbi.udel.edu --quiet --eval "db.medline.aligned.find({},{docId:1,_id:0}).forEach(function(i){print(i.docId)})" pgenn > in_mongo.txt`<br>`sort -u -o in_mongo.txt in_mongo.txt`<br>`sort -u -o pubmed_result_all.txt pubmed_result_all.txt`<br>`comm -12 in_mongo.txt pubmed_result_all.txt > pgenn_ids_existing.txt`<br>`comm -13 in_mongo.txt pubmed_result_all.txt > pubmed_result_new.txt`<br>Then:<br>`source /home/jcowart/projects/textmine_raw_parse/venv/bin/activate`<br>`nohup python .../text-indexing/retrieve/retrieve_pmid.py /data/textminingdata/pgenn/2024baseline/pubmed_result_all.txt /data/textminingdata/pgenn/2024baseline/doc_in.json > retrieve_pmid.log &` |
| **Inputs** | `esearch_pubmed.sh` output → `pubmed_result_all.txt`; for update, existing docIds from MongoDB `pgenn`. |
| **Outputs** | `doc_in.json` in pgenn baseline folder. |
| **Notes** | pGenN has separate UI (https://research.bioinformatics.udel.edu/itextmine/pgenn); Medline only; often run last and can take weeks. |

---

## 9. Pipeline Execution (Process + Postprocess)

All tool scripts live in **`/opt/textmining/pipeline_scripts`** on hershey. Edit each script to point to the correct data folder/file before running. **Run only one process at a time and monitor resource usage on hershey.**

### 9.1 RLIMS / EFIP – Medline

| Step | Command | Notes |
|------|--------|------|
| Process | `nohup sh process_medline_rlims.sh > logs/process_medline_rlims.log &` | Runs both RLIMS and EFIP for Medline; wait for completion. |
| Postprocess RLIMS | `nohup sh postprocess_rlims_medline.sh > logs/postprocess_rlims_medline.log` | Or `postprocess_medline_rlims_update.sh` for update. |
| Postprocess EFIP | `nohup sh postprocess_efip_medline.sh > logs/postprocess_efip_medline.log &` | Or `postprocess_medline_efip_update.sh` for update. |

### 9.2 RLIMS / EFIP – PMC

| Step | Command | Notes |
|------|--------|------|
| Process | `nohup sh process_pmc_rlims.sh > logs/process_pmc_rlims.log &` | RLIMS and EFIP for PMC. |
| Postprocess RLIMS | `nohup sh postprocess_rlims_pmc.sh > logs/postprocess_rlims_pmc.log &` | Or `postprocess_pmc_rlims_update.sh`. |
| Postprocess EFIP | `nohup sh postprocess_efip_pmc.sh > logs/postprocess_efip_pmc.log &` | After the run, pick a record from `db.pmc.aligned.pped.relation_centric` and validate if UniProt ID is populated, e.g. `db.pmc.aligned.pped.relation_centric.find({pmid: '10444066'})`. If not, verify UniProt and Pubtator steps were run. Or use `postprocess_pmc_efip_update.sh` for update mode. |

### 9.3 Mirtex – Medline and PMC

| Step | Command |
|------|--------|
| Medline process | `nohup sh process_medline_mirtex.sh > logs/process_medline_mirtex.log &` |
| Medline postprocess | `nohup sh postprocess_mirtex_medline.sh > logs/postprocess_mirtex_medline.log &` (or update variant). |
| PMC process | `nohup sh process_pmc_mirtex.sh > logs/process_pmc_mirtex.log &` |
| PMC postprocess | `nohup sh postprocess_mirtex_pmc.sh > logs/postprocess_mirtex_pmc.log &` (or update variant). |

### 9.4 eGARD (Medline, update only)

| Step | Command |
|------|--------|
| Process | `nohup sh process_egard.sh > logs/process_egard.log &` |
| Cat | `nohup sh cat_medline_egard.sh > logs/cat_medline_egard.log &` |
| Postprocess | `nohup sh postprocess_egard_medline_update.sh > postprocess_egard_medline_update.log &` |

### 9.5 pGenN (Medline only; run last if needed)

| Step | Command |
|------|--------|
| Process | `process_pgenn.sh` |
| Cat | `cat_medline_pgenn.sh` |
| Postprocess | `postprocess_pgenn.sh` |

---

## 10. Summary and Production

### 10.1 Summary scripts (for search)

After all tools have been run, update summary data used by search:

| Item | Detail |
|------|--------|
| **Command(s)** | `cd /home/jcowart/projects/textmine_raw_parse`<br>`mongo -host beadle.dbi.udel.edu mongo-script/summary/summary_medline.js`<br>`mongo -host beadle.dbi.udel.edu mongo-script/summary/summary_pmc.js`<br>Long run: `nohup mongo -host beadle.dbi.udel.edu mongo-script/summary/summary_medline.js 2> error.txt 1> output.txt &` (Chuming: start 2023-07-04_08:25, end 2023-07-05_20:41) |
| **Inputs** | MongoDB on beadle (medline_current, pmc_current, and tool DBs). |
| **Outputs** | Summary collections/databases on beadle used by the search UI. |
| **Notes** | Original doc notes this was never fully documented; the above reflects tested usage. |

### 10.2 Production

- **itextmine_test** is directly connected to MongoDB on beadle (no password in doc).
- URL: https://research.bioinformatics.udel.edu/itextmine_test/integrate
- Copy to Tatum to move to production (see Backup and Restore for restore steps).

---

## 11. Backup and Restore

See the heading **"Backup of all data in beadle"** in this document for the full procedure.

### 11.1 Backup (beadle → dump)

- Test/Dev database is on beadle. It is tunneled on hershey. If the database is not available, tunnel it so it can be accessed on hershey: `nohup ssh -f -N -L 27017:localhost:27017 beadle.dbi.udel.edu`.
- `cd /data/textminingdata/backup`, `mkdir 2022_03_01` (or date), `cd 2022_03_01`, `mongodump --host beadle.dbi.udel.edu --gzip`.

### 11.2 Restore (to tatum)

- Restore one namespace at a time; not all collections belong on tatum.
- Dry run example: `mongorestore --host tatum.dbi.udel.edu --gzip --nsInclude="rlims.*.aligned*" --dryRun --verbose dump/`.
- Example single DB: `mongorestore --host tatum.dbi.udel.edu --gzip --nsInclude="rlims.medline*" dump/`.
- Current needed collections on tatum (drop target, then restore):  
  `mongorestore --host tatum.dbi.udel.edu --gzip --nsInclude="medline_current.*" --nsInclude="pmc_current.*" --nsInclude="rlims.*.aligned*" --nsInclude="efip.*.aligned*" --nsInclude="mirtex.*.aligned*" --nsInclude="egard.*.aligned*" --nsInclude="pgenn.*" --nsInclude="summary.*" --nsInclude="pubtator.*" --nsInclude="doid.*" --nsInclude="uniprot.*" --nsInclude="emind.*" --nsInclude="covid19.*" --drop --dryRun --verbose dump/` then run without `--dryRun` when satisfied.

---

## 12. Download Page Exports

Create files for the download page:

```bash
mongoexport --host beadle.dbi.udel.edu --db=rlims --collection=medline.aligned --out=rlims.medline.json
mongoexport --host beadle.dbi.udel.edu --db=rlims --collection=pmc.aligned --out=rlims.pmc.json
```

---

## 13. One-Time Setup

### 13.1 Text parser (Medline/PMC XML parsing)

- `cd /home/jcowart/projects/textmine_raw_parse`
- `git clone https://github.com/udel-biotm-lab/text-parser.git`
- `virtualenv venv`, `source venv/bin/activate`
- `pip install lxml tqdm shortuuid glog`

### 13.2 Sentence split (nlputils)

- Maven 3.6 required; protobuf tests may be skipped (incompatible Python); grpc-java/compiler may fail.
- `git clone https://github.com/leebird/nlputils/`, `source venv/bin/activate`, `cd nlputils/`, `mkdir dep`
- `./scripts/export_path.sh`, `./scripts/clear_init.sh`, `./scripts/init.sh` (init may fail)
- `./scripts/compile_document_proto.sh`: put `protoc` on PATH; from `${DEPENDENCY_PATH}/protobuf`: `make clean`, `./configure --prefix=${ROOT_PATH}/../venv/`, `make check`, `make install`; run `protoc --version` to verify; copy `${DEPENDENCY_PATH}/grpc/bins/opt/protobuf/protoc` to `../venv/bin/` and `${DEPENDENCY_PATH}/grpc/bins/opt/*` to `../venv/bin/` for grpc_python_plugin; for grpc-java compiler, download `protoc-gen-grpc-java-1.6.1-linux-x86_64.exe` into `grpc-java/compiler/build/exe/java_plugin/`, `chmod +x`.
- Protobuf release: https://github.com/protocolbuffers/protobuf/releases/tag/v3.4.1

### 13.3 Lucene indexer (pylucene)

- `cd /home/jcowart/projects/textmine_raw_parse/`, `git clone https://github.com/udel-biotm-lab/text-indexing`
- Install pylucene per http://lucene.apache.org/pylucene/install.html; use **6.4.1**.
- Build JCC: `pushd jcc`, set `JCC_JDK`, `JAVA_HOME`, `PATH`, `python setup.py build`, `popd`
- Edit `Makefile`: set `PREFIX_PYTHON`, `ANT`, `PYTHON`, `JCC` (e.g. `JCC=$(PYTHON) $(PREFIX_PYTHON)/lib/python2.7/site-packages/JCC-3.4-py2.7-linux-x86_64.egg/jcc/__init__.py`), then `make`.
- If Ivy resolution fails: `rm -r ~/.ivy2/cache`.

### 13.4 Pubtator (readers + alignment)

- `cd /home/jcowart/projects/textmine_raw_parse/`, `git clone https://github.com/udel-biotm-lab/readers`, `cd readers`, `python setup.py install`, `cd ..`, `git clone https://github.com/udel-biotm-lab/alignment`, `cd alignment`, `python setup.py install`. Rerun if code changes.

### 13.5 Mongo scripts

- `cd /home/jcowart/projects/textmine_raw_parse/`, `git clone git@github.com:udel-biotm-lab/mongo-script.git`

### 13.6 Tokenize without server (optional)

- `cd .../nlputils/server/nlpserver`
- `java -cp lib/stanford-corenlp-3.8.0-models.jar:target/appassembler/repo/edu/stanford/nlp/stanford-corenlp/3.8.0/* edu.stanford.nlp.pipeline.StanfordCoreNLP -annotators tokenize,ssplit`

---

## 14. High-Level Flow Diagram

```mermaid
flowchart TB
  subgraph medline [Medline]
    M_dl[Download baseline/updates]
    M_parse[parse_medline_xpath.py]
    M_split[split_sentence.py]
    M_index[index_medline.py]
    M_mongo[Mongo import medline_current]
    M_dl --> M_parse --> M_split --> M_index --> M_mongo
  end

  subgraph pmc [PMC]
    P_dl[Download oa_bulk]
    P_parse[parse_pmc_xml.py]
    P_filter[filter_pmc.py optional]
    P_split[split_sentence.py]
    P_index[index_pmc.py]
    P_mongo[Mongo import pmc_current]
    P_dl --> P_parse --> P_filter --> P_split --> P_index --> P_mongo
  end

  subgraph ref [Reference data]
    Pub[Pubtator download and align_entity]
    DO[Disease Ontology oboparser and import]
    Uni[UniProt extract and parser]
  end

  subgraph docsets [Doc-set retrieval]
    Rlims[search_medline/search_pmc rlims]
    Mirtex[search_medline/search_pmc mirtex]
    Egard[retrieve_pmid egard]
    Pgenn[retrieve_pmid pgenn]
  end

  subgraph pipeline [Pipeline scripts]
    Proc[process_* scripts]
    Post[postprocess_* scripts]
    Proc --> Post
  end

  M_mongo --> Pub
  M_mongo --> Rlims
  M_mongo --> Mirtex
  P_mongo --> Rlims
  P_mongo --> Mirtex
  Rlims --> Proc
  Mirtex --> Proc
  Egard --> Proc
  Pgenn --> Proc
  Pub --> Post
  DO --> Post
  Uni --> Post

  subgraph final [Final]
    Summary[summary_medline.js and summary_pmc.js]
    Backup[mongodump and restore to tatum]
    Export[mongoexport for download page]
  end

  Post --> Summary --> Backup
  Summary --> Export
```

---

## 15. Path Verification (Server)

Because SSH to hershey requires interactive password authentication, path and script verification was not performed automatically. After logging in with:

```bash
ssh gunjanpr@hershey.dbi.udel.edu
```

run the following to confirm paths and files (adjust if your base paths differ):

```bash
# Data and corpus
ls -la /data/textminingdata
ls -la /data/textminingdata/corpus
ls -la /data/textminingdata/corpus/medline
ls -la /data/textminingdata/corpus/pmc
test -f /data/textminingdata/corpus/prep_medline.sh && echo "prep_medline.sh exists"
test -f /data/textminingdata/corpus/prep_pmc.sh && echo "prep_pmc.sh exists" || test -f /data/textmining/prep_pmc.sh && echo "prep_pmc.sh under /data/textmining"

# Project
ls -la /home/jcowart/projects/textmine_raw_parse
ls -la /home/jcowart/projects/textmine_raw_parse/text-parser
ls -la /home/jcowart/projects/textmine_raw_parse/text-indexing
ls -la /home/jcowart/projects/textmine_raw_parse/nlputils/server/nlpserver
ls -la /home/jcowart/projects/textmine_raw_parse/mongo-script
ls -la /home/jcowart/projects/textmine_raw_parse/alignment

# Pipeline and opt
ls -la /opt/textmining/pipeline_scripts
ls -la /opt/textmining/uniprot
ls -la /opt/textmining/align
```

To inspect any script (e.g. to document “what happens in code” in more detail):

```bash
head -n 150 /home/jcowart/projects/textmine_raw_parse/text-parser/parse_medline_xpath.py
head -n 150 /home/jcowart/projects/textmine_raw_parse/text-indexing/index/index_medline.py
# etc.
```

---

*End of iTextMine workflow detailed documentation.*
