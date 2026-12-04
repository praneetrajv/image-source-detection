# Image Source Detection

A digital-image forensics prototype that answers a simple question:

> Given a suspicious or reposted image, who likely posted the original, and how did copies move through a social network?

The system does **not** rely on metadata alone. Metadata is easy to strip or fake. Instead it stores a visual fingerprint of every uploaded image and models the social graph those images travel through. When a query arrives, it ranks near-duplicates and walks repost edges back to the earliest strong match.

Built during an IFSCR summer internship (project P11, *Image Source Identification in Social-Media-Like Networks*). This repository is the cleaned **CLIP + graph** prototype. Earlier SIFT + histogram drafts were dropped because they do not match the final code.

**Repository:** [github.com/praneetrajv/image-source-detection](https://github.com/praneetrajv/image-source-detection)

---

## Quick start

```bash
git clone https://github.com/praneetrajv/image-source-detection.git
cd image-source-detection
python -m venv .venv
.venv\Scripts\activate            # macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

1. Wait for **CLIP ready** in the status bar (the first launch downloads the model, about 600 MB).
2. Click **Load sample network**.
3. Open **Trace source**, pick `P_sunset_dave`, click **Trace selected post**.
4. The origin is Bob's `P_sunset_bob`, and the **Network graph** tab highlights the repost path.

Next: [try the rest of the sample network](#try-the-sample-network) or [use your own images](#use-your-own-images).

---

## Screenshots

| Sample network graph | Tracing a repost |
|---|---|
| ![Network graph after loading the sample network](docs/screenshots/01-sample-network-graph.png) | ![Trace result for P_sunset_dave with side-by-side comparison](docs/screenshots/02-trace-repost.png) |
| **Tracing an uploaded image** | **Posts table with repost links** |
| ![Trace result for an image that was never posted](docs/screenshots/03-trace-uploaded-image.png) | ![Posts tab showing the Repost of column](docs/screenshots/04-posts-tab.png) |

---

## Table of contents

1. [Quick start](#quick-start)
2. [Screenshots](#screenshots)
3. [Try the sample network](#try-the-sample-network)
4. [Use your own images](#use-your-own-images)
5. [Problem](#problem)
6. [What this project does](#what-this-project-does)
7. [What this project is not](#what-this-project-is-not)
8. [High-level architecture](#high-level-architecture)
9. [How source tracing works](#how-source-tracing-works)
10. [Methods and tools](#methods-and-tools)
11. [Graph model](#graph-model)
12. [Scoring and thresholds](#scoring-and-thresholds)
13. [Choosing the original post](#choosing-the-original-post)
14. [Cleaning up](#cleaning-up)
15. [GUI reference](#gui-reference)
16. [Command line](#command-line)
17. [Project layout](#project-layout)
18. [Installation](#installation)
19. [Running the app](#running-the-app)
20. [Optional DGL backend](#optional-dgl-backend)
21. [Tests](#tests)
22. [Data storage](#data-storage)
23. [Changelog](#changelog)
24. [Limitations](#limitations)
25. [Future work](#future-work)
26. [Resume blurb](#resume-blurb)
27. [License](#license)

---

## Try the sample network

`samples/` ships a small ready-made network so you can see the tracer work without finding test images yourself.

```text
samples/
├── network.json                       # users, follows, posts, likes
├── images/                            # the posts
│   ├── sunset_original.jpg            # bob's original
│   ├── sunset_crop.jpg                # alice: cropped + recompressed repost
│   ├── sunset_crop_screenshot.jpg     # dave: phone screenshot of alice's repost
│   ├── city_original.jpg              # carol's original
│   ├── city_meme.jpg                  # erin: same photo with a meme caption
│   └── forest_original.jpg            # frank: unrelated
└── queries/                           # never posted; use with "Trace uploaded image"
    ├── query_sunset_screenshot.jpg    # a fresh screenshot of the sunset
    └── query_unrelated.jpg            # matches nothing
```

**Load it:** click **Load sample network** in the GUI, or run `python -m image_source_detection load samples/network.json --reset`. Loading replaces whatever is in the database, and the app asks before it does.

**What to try and what you should see:**

| Trace this | How | Expected origin |
|---|---|---|
| `P_sunset_dave` (screenshot of a repost) | Trace source → pick the post | `P_sunset_bob` by bob, path ends at dave |
| `P_sunset_alice` (crop) | Trace source → pick the post | `P_sunset_bob` by bob |
| `P_city_erin` (meme) | Trace source → pick the post | `P_city_carol` by carol |
| `P_forest_frank` | Trace source → pick the post | itself, with no earlier near-duplicate |
| `samples/queries/query_sunset_screenshot.jpg` | **Trace uploaded image** | `P_sunset_bob` by bob |
| `samples/queries/query_unrelated.jpg` | **Trace uploaded image** | none: "looks original in the current network" |

The posts table shows which posts were auto-linked as reposts in the **Repost of** column. A heavily edited copy (like the meme) may not get a link but is still traced to its origin by similarity and time.

The sample pictures are simple generated scenes, so no personal photos are in the repo. To regenerate them, or to rebuild the edited copies from your own photos, see [`scripts/make_sample_images.py`](scripts/make_sample_images.py):

```bash
python scripts/make_sample_images.py           # rebuild edits from samples/images/*_original.jpg
python scripts/make_sample_images.py --fresh   # also regenerate the placeholder originals
```

---

## Use your own images

### Option A: click through the GUI (a few images)

1. **Reset database** (top right) if you want to start empty.
2. **Users** tab: add a user for each poster, e.g. `bob`, `alice`.
3. **Posts** tab: pick a user, **Browse** to an image, and optionally type a timestamp `YYYY-MM-DD HH:MM:SS`. Post the original first, then the copies.
4. **Relationships** tab (optional): add follows and likes.
5. **Trace source**: pick a post, or **Trace uploaded image** with a copy you never posted.

If you leave the timestamp blank, the photo's EXIF date is used, then the file's modified time.

### Option B: describe the network in a file (recommended)

1. Make a folder with your images:

   ```text
   my_network/
   ├── network.json
   └── images/
       ├── trip_original.jpg
       └── trip_whatsapp.jpg
   ```

2. Copy `samples/network.json` into it and edit it:

   ```json
   {
     "users": [
       {"id": "U_me",     "username": "me",     "bio": "took the photo"},
       {"id": "U_friend", "username": "friend"}
     ],
     "follows": [["U_friend", "U_me"]],
     "posts": [
       {"id": "P_trip",       "user": "U_me",     "image": "images/trip_original.jpg", "timestamp": "2026-03-01 18:00:00"},
       {"id": "P_trip_share", "user": "U_friend", "image": "images/trip_whatsapp.jpg", "timestamp": "2026-03-02 09:15:00"}
     ],
     "likes": [["U_me", "P_trip_share"]]
   }
   ```

3. Check the file. This is instant and does not load CLIP:

   ```bash
   python -m image_source_detection check my_network/network.json
   ```

   Every problem is listed at once, e.g. a missing image or a follow that names an unknown user.

4. Load it: in the GUI click **Load network file...** and pick `network.json`, or run

   ```bash
   python -m image_source_detection load my_network/network.json --reset
   ```

5. Trace: in the GUI as above, or

   ```bash
   python -m image_source_detection trace P_trip_share
   python -m image_source_detection trace path/to/some_copy.jpg
   ```

**File format reference**

| Field | Required | Notes |
|---|---|---|
| `users[].username` | yes | Must be unique (case-insensitive). |
| `users[].id` | no | Defaults to `U_<username>`. |
| `users[].bio` | no | |
| `posts[].user` | yes | A user id or username. |
| `posts[].image` | yes | Path relative to the JSON file (or absolute). |
| `posts[].id` | no | Defaults to `P_<image file name>`. |
| `posts[].timestamp` | no | `YYYY-MM-DD HH:MM:SS`. **Decides who posted first.** Blank uses EXIF, then file time. |
| `posts[].caption` | no | |
| `follows` | no | `[follower, followee]` pairs (ids or usernames). |
| `likes` | no | `[user, post_id]` pairs. |

Posts are added oldest first whatever order the file lists them in, so each copy can be linked back to an earlier post.

**Tips**

- `my_network/` is in `.gitignore`, so your photos are not committed by accident.
- To keep the sample network and your own side by side, give the CLI a separate database: `python -m image_source_detection --data-dir my_data load my_network/network.json`. The GUI always uses `data/`.

---

## Problem

Images move across social networks as screenshots, crops, recompressions, and unattributed reposts. For digital forensics that creates two failures:

- **Content-only matching** can say “these two pictures look alike” but cannot say *who posted first*.
- **Metadata-only analysis** (EXIF camera tags, download timestamps) is unreliable because apps strip or rewrite those fields.

This prototype combines both sides: a visual near-duplicate detector and a small simulated social network. The visual layer finds the cluster of matching posts. The graph + timestamps recover the likely original poster.

---

## What this project does

- Builds a **directed social graph** of users and posts (`follows`, `posted`, `likes`, `reposted_from`).
- Fingerprints every uploaded image with:
  - **CLIP ViT-B/32** image embeddings (semantic / visual similarity)
  - **perceptual hash (pHash)** (near-duplicate / screenshot detection)
- When a new post looks like an older one, writes a **`reposted_from` edge** to the earliest strong match.
- Traces a selected post or an uploaded query image back to the **likely original post and poster**.
- Ranks matches by a combined CLIP + pHash score so stronger provenance evidence is first.
- Uses **follow-graph PageRank only as an “amplifier” hint**, not as the origin.
- Provides a **Tkinter GUI** to post, follow, like, delete, reset, visualize the graph, and inspect side-by-side images.
- Uses **EXIF DateTimeOriginal** (then file mtime) when the operator does not type a timestamp.

It is a **desktop prototype** for a simulated network, not a crawler for Twitter / Instagram / WhatsApp.

---

## What this project is not

- Not a production forensic lab tool and not a court-ready provenance system.
- Not a web app or API server.
- Not a live social-media scraper.
- Not the older SIFT + color-histogram experiment from early internship drafts.
- Not a claim that CLIP cosine *is* a probability of “same photo.” Scores are ranked evidence, not calibrated confidence.

---

## High-level architecture

```text
                    ┌──────────────────────────┐
  image file  ───►  │  Fingerprint             │
                    │  CLIP embedding (L2)     │
                    │  pHash (64-bit)          │
                    │  timestamp (EXIF/mtime)  │
                    └────────────┬─────────────┘
                                 │
                                 ▼
                    ┌──────────────────────────┐
                    │  NetworkX MultiDiGraph   │
                    │  users, posts, edges     │
                    │  embeddings/*.npy        │
                    │  hashes.json             │
                    └────────────┬─────────────┘
                                 │
          query post or file ───►│  retrieve near-matches
                                 │  walk / reconstruct path
                                 ▼
                    ┌──────────────────────────┐
                    │  Trace result            │
                    │  origin + ranked matches │
                    │  path + amplifier hint   │
                    └──────────────────────────┘
```

| Layer | File | Role |
|---|---|---|
| GUI | `image_source_detection/gui.py` (launched by `app.py`) | Tabs for users, posts, relationships, tracing, graph. CLIP work runs on a background thread. |
| Core tracer | `image_source_detection/detector.py` | Fingerprints, graph mutations, origin selection, JSON+NPY persistence. |
| Match rules | `image_source_detection/scoring.py` | Combined score, search and link tests. |
| Helpers | `image_source_detection/utils.py` | Timestamps (EXIF/mtime), cosine and pHash similarity, CLIP output handling. |
| Config | `image_source_detection/config.py` | Thresholds, CLIP model id, default `data/` location. |
| Network files | `image_source_detection/network_file.py` | Validate and load a whole network from JSON (samples and your own). |
| Command line | `image_source_detection/cli.py` | `check`, `load`, `list`, `trace` without the GUI. |
| Optional backend | `image_source_detection/dgl_backend.py` | Same CLIP lookup on a DGL heterograph. Not used by the GUI. |
| Tests | `tests/` | Scoring, origin fallback, likes, delete/reset, persistence, network files. No CLIP download. |

---

## How source tracing works

End-to-end, one query goes through these stages.

### 1. Fingerprint the query

For a stored post, the system already has a CLIP vector and a pHash. For an uploaded file it computes both on the spot:

1. Open the image as RGB.
2. Run **CLIP ViT-B/32** (`openai/clip-vit-base-patch32`) and **L2-normalize** the embedding so cosine similarity is a true inner product.
3. Compute a **64-bit pHash** with `imagehash.phash`.
4. If no manual timestamp was given, read **EXIF DateTimeOriginal**, then DateTimeDigitized / DateTime, then the file’s last-modified time.

### 2. Retrieve candidate near-matches

Every stored post is compared to the query:

| Signal | Meaning | Default keep rule |
|---|---|---|
| CLIP cosine | Visual / semantic similarity in \([-1, 1]\) | cosine ≥ **0.85** |
| pHash Hamming distance | Bit flips between 64-bit hashes | distance ≤ **5** |

A post is a **retrieve candidate** if **either** test passes. That is intentional: screenshots of the same photo often have pHash 0, while a crop or filter may survive on CLIP even if the hash drifts.

The GUI slider changes only the CLIP retrieve cutoff (0.50–0.99). The pHash max distance is a spinbox (0–20).

### 3. Score and rank

Each candidate gets a combined score:

```text
combined = 0.7 * clip_cosine + 0.3 * (1 - hamming / 64)
```

CLIP is weighted higher because it survives more edits. pHash is the cheap near-duplicate vote. Results are sorted by combined score, then CLIP, then smaller hash distance.

### 4. Auto-link a repost edge (on ingest, not only on trace)

When **adding** a post, the same comparison runs against earlier posts. A `reposted_from` edge is written only if the match is **stricter** than retrieve:

- CLIP ≥ **0.90** and pHash ≤ **5**, or
- combined score ≥ **0.88**

and the other post is **earlier**. The edge points from the new post to the **earliest** linkable original, not to the most similar recent copy. That keeps chains pointing at the source instead of a mid-path viral account.

Retrieve is allowed to be loose. Linking is not. A lucky pHash collision should not invent fake provenance.

### 5. Recover the origin

For a query post `Q`:

1. Collect retrieve matches.
2. Prefer **link-quality** matches as origin candidates; if none exist, fall back to retrieve-quality matches. `Q` itself is always a candidate.
3. Sort candidates by:
   1. **earliest timestamp**
   2. **shortest path** on the `reposted_from` graph
   3. **highest combined score**
4. If a stored repost chain already walks from `Q` back to that origin, use that path.
5. If no edge was stored (posts added in reverse order, or just under the link cutoff), still pick the earliest strong match and mark the result as an **edge fallback**.

Follow-graph **PageRank is not used to pick the origin**. A later popular account that many people follow would otherwise look like the source. PageRank is reported separately as “likely amplifier.”

### 6. Show evidence

The GUI lists the origin first (green row), then other matches with CLIP / pHash / combined / time. It shows the two images side by side. The network graph highlights:

| Color | Meaning |
|---|---|
| Gold | Chosen origin post |
| Orange | Intermediate posts on the path |
| Tomato | Query post |
| Green | Other posts |
| Blue | Users |
| Dashed red | `reposted_from` edges |
| Thick gold | Path edges |

---

## Methods and tools

### CLIP (ViT-B/32)

- **Library:** Hugging Face `transformers` + `torch`
- **Model:** `openai/clip-vit-base-patch32`
- **Why:** CLIP embeddings stay close for screenshots, mild crops, and recompression — the edits that show up in social reposts — without needing a custom trained matcher.
- **How:** `CLIPModel.get_image_features`, then divide by the L2 norm. Cosine similarity is `dot(a, b)` after that normalization.
- **Device:** CUDA if PyTorch sees a GPU, otherwise CPU. First launch downloads the weights from Hugging Face (on the order of hundreds of MB). CPU load can take one to two minutes.

CLIP is **not** used here as a text–image model. Only the image tower is used.

### Perceptual hash (pHash)

- **Library:** `ImageHash` (`imagehash.phash`)
- **Why:** Extremely cheap near-duplicate test. A screenshot of the same photo often has Hamming distance 0. Unrelated photos sit far away (in a live test, ~31 / 64).
- **How:** 64-bit hash. Distance is the Hamming distance. Similarity used in the combined score is `1 - distance / 64`.

pHash alone is brittle on heavy crops. That is why it is OR-ed with CLIP for retrieval and AND-ed (or combined-score gated) for linking.

### NetworkX MultiDiGraph

- **Library:** `networkx`
- **Why:** The social context is a labeled directed graph. A `MultiDiGraph` is required so a user can both **post** and **like** the same post. A plain `DiGraph` would overwrite the `posted` edge with `likes`.

### PageRank (amplifier only)

- **Library:** `networkx.pagerank`
- **Where:** Follow subgraph among users who posted matching images.
- **Why not origin:** Incoming follow edges measure popularity, not first publication. The report labels it “likely amplifier.”

### Timestamps

Priority when the operator leaves the timestamp field blank:

1. EXIF `DateTimeOriginal` (tag 36867)
2. EXIF `DateTimeDigitized` (36868)
3. EXIF `DateTime` (306)
4. Filesystem mtime
5. Clock time as a last resort

A typed `YYYY-MM-DD HH:MM:SS` always wins and is stored as `timestamp_source = manual`.

### GUI and visualization

- **Tkinter / ttk** for the desktop UI
- **Pillow** for thumbs, sample-image generation, EXIF
- **Matplotlib + NetworkX** for the spring-layout graph, redrawn after every mutation

CLIP encode, sample-network build, and upload-trace run on a **worker thread** so the window does not freeze. Graph drawing stays on the UI thread.

### Persistence

| File | Contents |
|---|---|
| `data/graph.json` | Nodes and typed edges |
| `data/hashes.json` | Post ID → pHash hex |
| `data/embeddings/<post_id>.npy` | L2-normalized CLIP vector |
| `data/stored_images/` | Copy of each posted file |
| `samples/` | Shipped demo network and images (read-only; never modified by the app) |

### What was rejected

OpenCV SIFT, color histograms, and “temporal graphs” appear in older internship posters. They are **not** in this repo. The live prototype is CLIP + pHash + NetworkX.

---

## Graph model

```text
  alice ──follows──► bob
    │                 │
    │ posted          │ posted
    ▼                 ▼
  P_repost ──reposted_from──► P_orig
    ▲
    │ likes
  carol
```

| Node type | Attributes |
|---|---|
| `user` | `username`, `bio`, `created_at` |
| `post` | `image_path`, `caption`, `timestamp`, `timestamp_source`, `likes` |

| Edge type | Direction | Meaning |
|---|---|---|
| `follows` | follower → followee | Social follow |
| `posted` | user → post | Authorship |
| `likes` | user → post | Like (separate multi-edge from `posted`) |
| `reposted_from` | later post → earlier post | Near-duplicate provenance |

IDs are generated as `U` / `P` plus 8 hex characters. You do not type them unless you are calling the Python API.

---

## Scoring and thresholds

```text
clip_cosine(a, b) = dot(a, b)          # after L2-normalization
phash_sim         = 1 - hamming / 64
combined          = 0.7 * clip_cosine + 0.3 * phash_sim
```

| Gate | Default | Used for |
|---|---|---|
| CLIP retrieve | `0.85` | Candidate list (OR with pHash) |
| pHash retrieve / link distance | `5` | Candidate list and strict link |
| CLIP link | `0.90` | Writing `reposted_from` (AND with pHash) |
| Combined link | `0.88` | Alternate way to write `reposted_from` |

**Worked example from a live run on this machine**

A WhatsApp photo vs a screenshot of that same photo:

| Pair | CLIP cosine | pHash distance | Combined | Decision |
|---|---:|---:|---:|---|
| original vs screenshot | 0.947 | 0 | 0.963 | retrieve + auto-link |
| either vs an unrelated later photo | ~0.42 | 31 | ~0.45 | ignored |

Constants live in `image_source_detection/config.py`:

```python
DEFAULT_CLIP_THRESHOLD = 0.85
DEFAULT_LINK_CLIP_THRESHOLD = 0.90
DEFAULT_PHASH_THRESHOLD = 5
DEFAULT_LINK_COMBINED_THRESHOLD = 0.88
```

---

## Choosing the original post

In words: **earliest strong visual match**, then **shortest stored repost path**.

```text
candidates = link-quality matches, else retrieve matches
candidates += the query post itself

sort by (timestamp ASC, path_length ASC, combined DESC)
origin = first candidate

if a reposted_from walk reaches that origin:
    path = that walk
else:
    path = [origin, query]   # fallback, no stored edge
```

PageRank on `{users who posted a match}` is attached as `centrality_username` only.

---

## Cleaning up

- **Delete selected user** removes the user and every post they made (plus stored files and embeddings).
- **Delete selected post** removes one post and its fingerprint.
- **Unfollow** / **Unlike** remove those edges.
- **Reset database** wipes the whole store. Files in `samples/` and your own image folders are never touched.

---

## GUI reference

| Tab | What you do |
|---|---|
| **Users** | Add a username + optional bio. Delete the selected user. |
| **Posts** | Choose a poster, browse an image, optional caption and timestamp. Delete the selected post. Double-click a row to preview. |
| **Relationships** | Add follow, unfollow selected row, like / unlike. |
| **Trace source** | Pick a post or upload a query file. Adjust CLIP retrieve threshold and pHash max distance. |
| **Network graph** | Auto-refreshes after every change. **Clear path highlight** removes gold/orange/red. |

Header buttons: **Load sample network**, **Load network file...**, **Reset database**. Status bar: current action + **Save database** (saves also happen automatically after each mutation).

CLIP encode, network loading, and upload-trace show a wait cursor and progress in the status bar. A second CLIP job, and deleting or resetting, are blocked until the first finishes. If CLIP failed to load, actions that need it say so and show the error.

---

## Command line

Everything the demo needs also works from a terminal. `python -m image_source_detection` with no arguments opens the GUI; with a command it runs the CLI.

| Command | What it does |
|---|---|
| `python -m image_source_detection check FILE` | Validate a network file (no CLIP). |
| `python -m image_source_detection load FILE [--reset]` | Load a network file into the database. |
| `python -m image_source_detection list` | Show posts, authors, times and repost links. |
| `python -m image_source_detection trace TARGET` | Trace a post id or an image path to its likely origin. |

Add `--data-dir DIR` before the command to use a database other than `data/`.

```text
$ python -m image_source_detection trace samples/queries/query_sunset_screenshot.jpg
Origin : P_sunset_bob by bob (2026-01-10 09:00:00)
...
```

---

## Project layout

```text
image-source-detection/
├── app.py                 # launcher: runs the Tkinter GUI
├── image_source_detection/
│   ├── __init__.py        # public API (ImageSourceDetector, scoring helpers)
│   ├── __main__.py        # python -m image_source_detection
│   ├── config.py          # thresholds, model id, data dir
│   ├── detector.py        # CLIP + pHash + NetworkX tracer
│   ├── scoring.py         # search / link match rules
│   ├── utils.py           # timestamps, similarity, CLIP output helpers
│   ├── network_file.py    # load / validate network JSON files
│   ├── cli.py             # check / load / list / trace commands
│   ├── gui.py             # Tkinter GUI
│   └── dgl_backend.py     # optional DGL experiment
├── samples/               # demo network: network.json, images/, queries/
├── scripts/
│   └── make_sample_images.py
├── docs/
│   └── screenshots/       # images used in this README
├── requirements.txt
├── LICENSE                # MIT
├── README.md
├── tests/
│   ├── test_detector.py
│   └── test_network_file.py
└── data/                  # created at runtime, mostly gitignored
    ├── graph.json
    ├── hashes.json
    ├── embeddings/
    └── stored_images/
```

---

## Installation

### Requirements

- **Python 3.10+** (developed on 3.12)
- Internet on **first** CLIP download
- A desktop session (Tkinter). This is not a headless server app.
- Optional NVIDIA GPU + CUDA PyTorch build. CPU works; it is slower.

### Windows (PowerShell)

```powershell
git clone https://github.com/praneetrajv/image-source-detection.git
cd image-source-detection

python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If script activation is blocked:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

or call `.\.venv\Scripts\python.exe app.py` without activating.

### macOS / Linux

```bash
git clone https://github.com/praneetrajv/image-source-detection.git
cd image-source-detection

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

On Debian/Ubuntu you may also need:

```bash
sudo apt install python3-tk python3-venv
```

### What gets installed

| Package | Used for |
|---|---|
| `torch` | CLIP inference |
| `transformers` | CLIP model + processor |
| `Pillow` | Images, EXIF, sample generation |
| `ImageHash` | pHash |
| `networkx` | Social graph + PageRank |
| `matplotlib` | Graph drawing |
| `numpy` | Embeddings and scoring |

`dgl` is **not** in `requirements.txt`. The main app does not import it.

---

## Running the app

Always start from the project root so `data/` lands next to the code:

```bash
python app.py
# or
python -m image_source_detection
```

First run:

1. Status bar shows **Loading CLIP (ViT-B/32)...**
2. Hugging Face may download `openai/clip-vit-base-patch32`.
3. Status changes to **CLIP ready**. Then load the sample network or your own.

If CLIP fails (no network, incompatible torch), you can still add users and follows, but posting and tracing uploaded images will refuse until the model loads.

### Python API (no GUI)

```python
from image_source_detection import ImageSourceDetector

det = ImageSourceDetector()          # data/ at the project root
det.load_clip()

bob = det.add_user("bob")
alice = det.add_user("alice")
det.follow(alice, bob)

p1, _ = det.add_post(bob, "original.jpg")
p2, linked = det.add_post(alice, "screenshot.png")

result = det.trace_source(post_id=p2)
print(result.origin.username, result.origin.clip_similarity, result.path)
print(result.reasoning)
```

Useful methods: `users`, `posts`, `follows`, `like`, `unlike`, `unfollow`, `delete_post`, `delete_user`, `reset`, `load_sample_network`, `find_similar`, `trace_source`.

Load a whole network file from Python:

```python
from image_source_detection.network_file import load_network_file

summary = load_network_file(det, "my_network/network.json", reset=True)
print(summary["linked"])   # {repost_post_id: source_post_id}
```

---

## Optional DGL backend

`dgl_backend.py` rebuilds the internship DGL experiment: a heterogeneous graph with `user/follows/user`, `user/posted/post`, and `post/posted_by/user`, plus CLIP nearest-neighbor lookup. The GUI never imports this file.

```bash
pip install dgl
python -m image_source_detection.dgl_backend path/to/original.jpg path/to/query.jpg
```

DGL wheels are OS- and torch-version specific. On some Windows setups the package imports and then fails on a missing `graphbolt` DLL. That error is caught; it cannot crash `app.py`. If you do not need the paper’s DGL mention, skip this file.

---

## Tests

```bash
python -m unittest discover -s tests -v
```

These tests **do not** download CLIP. They cover:

- cosine / pHash / combined scoring
- retrieve vs link gates
- origin walk when a `reposted_from` edge exists
- origin fallback when the edge is missing
- origin prefers earliest match over PageRank
- author can like their own post without losing `posted`
- JSON + `.npy` round-trip
- EXIF string parse and mtime fallback
- delete post, delete user, unfollow, unlike, reset
- the shipped sample network is valid and traces to the expected origins (with stand-in CLIP vectors)
- network-file errors are all reported (bad JSON, unknown users/posts, missing images, duplicates)

---

## Data storage

Runtime files under `data/` are gitignored except `.gitkeep` placeholders. After **Reset database**, `graph.json` is an empty graph and stored images and embeddings are deleted. `samples/` is never modified, so the sample network can always be loaded again.

If you copy the project, do **not** commit `data/stored_images/` if you posted personal photos.

To wipe everything by hand instead of the GUI:

```text
delete data/graph.json
delete data/hashes.json
delete data/embeddings/*.npy
delete data/stored_images/*   (keep .gitkeep)
```

---

## Changelog

**December 2026**

- **Sample network and network files.** `samples/` now ships a demo network (6 users, 6 posts, query images). Networks are described in one JSON format, loaded from the GUI (**Load sample network**, **Load network file...**) or the new CLI (`check`, `load`, `list`, `trace`).
- **Package layout.** The root-level `detector.py`, `app.py` and `dgl_backend.py` moved into the `image_source_detection/` package, with `config.py`, `utils.py` and `scoring.py` split out of the old `detector.py`. `python app.py` still works; the DGL demo is now `python -m image_source_detection.dgl_backend`.
- **Cleanup.** Removed the old `image_network.pkl` migration (and its unsafe `pickle.load`) and an unused `Match.is_origin` field.
- **GUI fixes.**
  - A failed CLIP load now shows the real error, and later actions say CLIP is unavailable instead of "still loading".
  - An invalid pHash threshold shows a message instead of failing silently.
  - Delete and reset are blocked while a CLIP job is running.
  - Image files are closed after reading, so stored images can be deleted on Windows.
  - A trace with no origin clears the previous comparison.
  - The image comparison stacks query and candidate vertically; the candidate used to be cut off.
- **Windows saves.** Writing `graph.json` / `hashes.json` retries briefly when antivirus or the search indexer holds the file (`PermissionError: [WinError 5] Access is denied`).

---

## Limitations

- The network is **simulated**. There is no connector to a real platform.
- Matching is **linear** over all stored embeddings. Fine for a demo, not for millions of posts (that would need FAISS / HNSW).
- CLIP cosine is **not** a calibrated probability of “same photograph.” Two different photos of the same landmark can score high.
- pHash can collide or fail on strong crops, overlays, or memes with added text.
- Origin quality depends on **who posted first in this graph**. If the true first copy was never ingested, the system reports the earliest copy it has.
- Combined score weights (`0.7 / 0.3`) and the numeric cutoffs are prototype defaults, not fitted on a labeled forensic dataset.
- The GUI is single-operator and local.

Treat every result as a **ranked hypothesis** for an investigator, not as a ground-truth source.

---

## Future work

Reasonable extensions that are **out of scope** for this repo:

- Approximate nearest neighbor index for large galleries
- Video keyframe provenance
- Fit retrieve/link thresholds on a labeled near-duplicate set
- Export a written trace report (JSON / PDF)
- Multi-user or server deployment

Do not put SIFT back unless you are comparing methods in a paper.

---

## Resume blurb

During my IFSCR summer internship I built an image source-detection prototype for digital image forensics. The system models a social network of users and posts (NetworkX / DGL) and stores visual fingerprints of uploaded images using CLIP embeddings and perceptual hashes. When a suspicious or reposted image is submitted, it finds near-matches by cosine similarity / hash distance and walks repost edges on the graph to recover the likely original post and poster. Matches are ranked by similarity confidence so investigators can prioritize the strongest provenance signal. A small GUI was used to demo posting, following, and source tracing end-to-end.

---

## License

MIT. See [LICENSE](LICENSE). Copyright (c) 2025 R Nithin Kumar Reddy.
