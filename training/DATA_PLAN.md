# Data plan

**Not yet approved.** The disease list, seasons and photo numbers must be confirmed by an agronomist
who works in KP.

How the datasets were checked: they were found by web search on 22 December 2026. We read the search
results, not the full dataset pages, and downloaded only a small part of PlantVillage. So check the
classes, numbers and licence on each page yourself.

> **Licence: you must check it.** Before you use a dataset, open its page and read the licence. Ask:
> may I use it in a public or paid app? Must I name the authors? Write down the licence, the link and
> the date. No clear licence means: do not use it, or ask the authors.

## 1. Disease list for the 5 new crops (agronomist must confirm)

| Crop | Diseases | Also needed |
|---|---|---|
| Maize | northern leaf blight, common rust, gray leaf spot, stalk rot | healthy |
| Onion | purple blotch, downy mildew, stemphylium leaf blight | healthy |
| Peach | leaf curl, brown rot, shot hole | healthy |
| Citrus | canker, greening, scab | healthy |
| Chilli | leaf curl virus, anthracnose, powdery mildew | healthy |

Questions for the agronomist:
- Are these the most important diseases in KP? What is missing?
- Which of them look the same in a photo? For example purple blotch and stemphylium leaf blight, or
  citrus greening and a lack of nutrients. A photo alone may not be enough for them.
- Stalk rot is inside the stem. Should the farmer cut the stem open for the photo?

Each new disease also needs a record in `data/diseases.json`. A crop cannot be released without it.

The model also needs **unknown** photos: other diseases, insect damage, lack of nutrients, other
plants, hands, soil, and photos that are not plants.

## 2. How much public data is there?

| Level | Meaning |
|---|---|
| GOOD START | Public photos exist for training. KP field photos are still needed for testing |
| LITTLE | Few photos, only lab photos, or the source is not clear |
| NOTHING FOUND | Our search found no public dataset. You must collect the photos |

| Crop | Disease | Level | Datasets (numbers from section 3) |
|---|---|---|---|
| Wheat | yellow rust | GOOD START | 3, 4, 5, 6 |
| Wheat | leaf rust | GOOD START | 4, 5, 7 |
| Wheat | stem rust | LITTLE | 4 |
| Wheat | powdery mildew | LITTLE | 5 |
| Wheat | loose smut | NOTHING FOUND | A 2017 paper (WDD2017) has smut photos. We found no download |
| Tomato | early blight, late blight, leaf curl virus | GOOD START | 1 (lab), 2, 8 |
| Tomato | septoria leaf spot, bacterial spot | GOOD START, mostly lab | 1 (lab), 2 |
| Potato | late blight | GOOD START | 1 (lab), 2, 9 |
| Potato | early blight | GOOD START, mostly lab | 1 (lab), 2. Dataset 9 says only "fungi" |
| Potato | common scab | LITTLE | 10 (about 60 photos). 11 has many, for scab level |
| Potato | blackleg | LITTLE | 10 (about 47 photos) |
| Maize | northern leaf blight | GOOD START | 1 (lab), 12, 13 |
| Maize | gray leaf spot | GOOD START | 1 (lab), 12, 14 |
| Maize | common rust | GOOD START, mostly lab | 1 (lab), 14 |
| Maize | **stalk rot** | **NOTHING FOUND** | |
| Onion | **purple blotch** | **LITTLE** | 15 (18 photos), 16 |
| Onion | **stemphylium leaf blight** | **LITTLE** | 15 (90 photos, mixed with another disease), 16 |
| Onion | **downy mildew** | **LITTLE** | 16 only, source not clear |
| Peach | leaf curl, brown rot, shot hole | LITTLE, check 17 first | 17 (from KP), 18, 19 |
| Citrus | canker | LITTLE | 20 (from Pakistan) |
| Citrus | greening | GOOD START, mostly lab | 1 (lab), 20 |
| Citrus | **scab** | **LITTLE** | 20 (about 15 fruit photos) |
| Chilli | leaf curl virus | GOOD START | 21, 22, 23 |
| Chilli | anthracnose | LITTLE | 21 (about 347 photos) |
| Chilli | powdery mildew | LITTLE | 22 |

**Weakest crops: onion, peach and citrus. Weakest diseases: maize stalk rot and wheat loose smut.**
Start collecting these first. Except for number 3 (yellow rust), 17 (peach) and 20 (citrus), we
found no dataset from Pakistan, and we found **no** KP field dataset for the other crops.

## 3. The datasets

"Numbers" are what the source or search result says. Different versions have different numbers.

| No. | Dataset | What we found | Lab or field |
|---|---|---|---|
| 1 | [PlantVillage](https://github.com/spMohanty/PlantVillage-Dataset) | About 54,300 leaf photos, 38 classes. Has tomato, potato, maize, peach (healthy and bacterial spot only) and orange (greening only). **Sources disagree about the licence** (CC0 or CC BY-SA 3.0) | Lab |
| 2 | [PlantDoc](https://github.com/pratikkayal/PlantDoc-Dataset) | About 2,600 photos collected from the internet, 13 plants. Page says CC BY 4.0 | Mostly field. Labels need a check |
| 3 | [NWRD, NUST Pakistan](https://www.mdpi.com/1424-8220/23/15/6942) | Wheat yellow (stripe) rust, whole fields. The rust areas are marked. The paper names the GitHub repo `dll-ncai/NUST-Wheat-Rust-Disease-NWRD` | Field, Pakistan |
| 4 | [Wheat_Rust_HLSS](https://ieee-dataport.org/documents/wheatrusthlss) | Healthy, stem, leaf and stripe rust, from India. You may need an account | Field |
| 5 | [John Innes Centre wheat](https://zenodo.org/records/7573133) | 999 photos: yellow rust, brown (leaf) rust, septoria, mildew, healthy | Field and glasshouse |
| 6 | [Wheat Leaf Dataset](https://data.mendeley.com/datasets/wgd66f8n6h) | Ethiopia: 208 stripe rust, 102 healthy, 97 septoria | Check |
| 7 | [Wheat nitrogen and leaf rust](https://data.mendeley.com/datasets/th422bg4yd) | India: leaf rust and lack of nitrogen | Check |
| 8 | [Tomato leaf diseases](https://data.mendeley.com/datasets/93h9p62kg4) | About 2,600 photos, for example 204 early blight and 166 late blight | Natural settings |
| 9 | [Potato, uncontrolled environment](https://data.mendeley.com/datasets/ptz377bwb8) | Indonesia: 3,076 photos in 7 groups such as "fungi" and "phytophthora", from a few farms | Field |
| 10 | [PotatoCare](https://data.mendeley.com/datasets/7vm7xskfg4) | 10,117 photos in 10 classes, but only 47 blackleg and 60 common scab | Check |
| 11 | [Potato scab and dry rot](https://data.mendeley.com/datasets/rgn2d2jb7f/1) | 9,106 photos of tubers. Labels were not confirmed in a laboratory | Lab |
| 12 | [CD&S maize](https://doi.org/10.48550/arXiv.2110.12084) | 2,112 field photos: northern leaf blight, gray leaf spot, northern leaf spot. Find the download link in the paper | Field |
| 13 | [Maize northern leaf blight](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6030791/) | 18,222 photos with marked spots, from a camera in the hand, a boom and a drone | Field |
| 14 | [Maize leaf, multi-format](https://data.mendeley.com/datasets/sb4wwjs8bz) | Bangladesh: 10 disease groups and healthy, with common rust and gray leaf spot | Check |
| 15 | [COLD onion](https://huggingface.co/datasets/Project-AgML/COLD_onion_leaf_disease_classification) | India: 815 photos: 426 healthy, 281 iris yellow virus, 90 stemphylium mixed with colletotrichum, 18 purple blotch | Field |
| 16 | [Onion on Roboflow](https://universe.roboflow.com/onion-leaf-disease-expert/onion-disease-hmx1h-c3jrc-n9dbe) | 7 classes with downy mildew, purple blotch and stemphylium. **No description of where the photos come from** | Not known |
| 17 | [Peach diseases in field images](https://data.mendeley.com/datasets/3pmj85snvw/1) | From authors in Peshawar, Kohat and Swat. **Probably your best peach source.** We could not see the classes. It contains many changed copies of photos | Field, KP |
| 18 | [Peach on Roboflow (zeerox)](https://universe.roboflow.com/zeerox/peach-disease) | Brown rot, shot hole, bacterial spot, healthy. Source of the photos not clear | Not known |
| 19 | [Peach on Roboflow (13)](https://universe.roboflow.com/dynamite-duelers-2/plant-diagnosis-ai-13--peach) | Bacterial spot and leaf curl. Source of the photos not clear | Not known |
| 20 | [Citrus fruits and leaves](https://data.mendeley.com/datasets/3f83gxmv57) | Sargodha, Pakistan: 759 photos: black spot, canker, scab, greening, melanose, healthy. Scab is only about 15 fruits | Collected in orchards. Check the background |
| 21 | [Chilli leaf (4 classes)](https://data.mendeley.com/datasets/wzc6r6w5w5) | Bangladesh: about 1,500 phone photos: anthracnose, cercospora, leaf curl, healthy | Field |
| 22 | [Chilli leaf (6 classes)](https://data.mendeley.com/datasets/tm3v4zmh7c) | Bangladesh: 8,814 photos with curl virus and powdery mildew | Field |
| 23 | [Chilli, Krishna River](https://data.mendeley.com/datasets/ymt8k9bjkn) | India: 1,856 original photos with curl virus. Do not use the 12,000 changed copies | Field |

Be careful:
- **Changed copies.** Many datasets contain turned or recoloured copies. Use the original photos only.
  `prepare_data.py` finds turned, mirrored and resized copies, but not every strongly changed copy.
- **No farm names.** Most public datasets do not say which farm a photo is from. Then give the whole
  dataset, or each upload session, one `location_id`. Do not invent farms.
- **Iris yellow virus, cercospora, melanose and so on** are not in our list. Label them `unknown`.

## 4. Lab photos and field photos

A lab photo shows one leaf on a plain background. A farmer's photo has soil, shade, other leaves and
hands. A model that is good on lab photos can be much worse in the field. Therefore:

- Lab photos may help in **training**. They never decide whether a crop is released.
- The report shows three separate results: lab, field from other places, and field from KP.
- Only **KP field photos** (`source` = `kp_field`) count for release.

## 5. When to take photos

A disease can be photographed only when it is there. **All months below are general estimates and must
be confirmed locally** with the KP Agriculture Department or an agronomist. The plains (Peshawar,
Mardan, D.I. Khan) and the hills (Swat, Dir, Chitral) can differ by a month or more.

| Crop | In the field (to be confirmed) | Best time to look for diseases (to be confirmed) |
|---|---|---|
| Wheat | Nov to May, later in the hills | Rusts and mildew: Feb to Apr. Loose smut: when the ears come out, about Mar to Apr |
| Maize | Main crop about Jun to Oct | Leaf blight, rust, gray leaf spot: Aug to Sep. Stalk rot: close to harvest |
| Tomato | Plains: spring to early summer. Hills: summer to autumn | Late blight in cool wet weeks, early blight in warm weeks, leaf curl when whitefly is common |
| Potato | Plains: autumn and spring crops. Hills: summer crop | Late blight: cool wet weeks. Common scab: at harvest. Blackleg: young to middle-aged plants |
| Onion | Plains: winter to spring. Hills: summer | Downy mildew: cool and wet, about Feb to Mar. Purple blotch and stemphylium: about Mar to May |
| Peach | Leaves from about Mar, harvest about May to Sep | Leaf curl: about Mar to May. Shot hole: spring. Brown rot: when the fruit is ripe |
| Citrus | Trees all year, harvest in winter | Canker and scab: after rain, on young leaves and fruit. Greening: autumn and winter |
| Chilli | About Apr to Oct | Leaf curl: summer. Anthracnose: ripe fruit after rain. Powdery mildew: dry, later in the season |

What we did find in sources:
[one study](https://agris.fao.org/search/ru/records/65df0a077c7033e84beca47e) recommends sowing maize
from 25 May to 15 June in Karak, Peshawar and Swat, and
[news reports](https://www.dawn.com/news/738314) about Swat peaches name a harvest between May and
September. The Pakistan Bureau of Statistics publishes
[crop calendars](https://www.pbs.gov.pk/sites/default/files/tables/agriculture_statistics/table_13_approved_crop_calendar_kharif.pdf).

One full year is needed to see all 8 crops. For wheat rust, start in February. Visit the same places
in a second year if you can, because weather changes how a disease looks.

## 6. How many photos

These are planning goals, not a promise of a good result.

| For each disease, and for healthy | Minimum to start | Better |
|---|---|---|
| Training photos (public and KP) | 300 | 1,000 |
| of these, KP field photos | 100 | 300 or more |
| KP field **test** photos | 50 | 100 or more |
| Different farms in KP | 30 | 60 or more |
| Different farms in the KP **test** set | 5 | 10 or more |
| Unknown photos for each crop (KP) | 300 | 1,000 |

- 5 photos from 60 farms are much better than 100 photos from 3 farms.
- About 15% of the farms go to the test set. So 50 test photos need about 350 KP photos of that disease.
- For a rare disease (loose smut, stalk rot, citrus scab) you may not reach this. Then leave it out
  and send those cases to an expert. That is better than a weak model.

## 7. Labelling with an agronomist

1. **Collect.** The person in the field writes a first idea, but this is not the label.
2. **First label.** An agronomist looks at each photo and chooses: a disease from the list, healthy,
   unknown, or "cannot tell from the photo".
3. **Second label.** A second agronomist labels all **test** photos and at least 1 in 5 training
   photos, without seeing the first answer.
4. **Different answers.** They discuss the photo. If they still do not agree, the photo is not used
   for that disease.
5. **Laboratory check** for diseases that look alike: citrus greening, leaf curl virus, blackleg and
   stalk rot. Send samples to a plant disease laboratory if you can.
6. **Write down** who labelled the photo and when. Count how often the two agreed. If two experts
   often disagree on a disease, the model cannot learn it from photos.
7. Keep the first photo files unchanged. Correct mistakes in the manifest, not in the photos.
