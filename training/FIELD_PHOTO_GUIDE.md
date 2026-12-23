# Field photo guide for KP

For everyone who takes photos for CropDoctor KP. An ordinary phone is fine. An agronomist should read
this guide before the first field trip.

## Before you go

- Ask the farmer for permission, and say what the photos are for: "to teach a computer to recognise
  crop diseases, and some photos may be sent to an internet service for testing".
- Do not photograph faces, children, houses, number plates or papers.
- Clean the camera lens. Charge the phone. Turn filters, beauty mode and flash off.
- Give the farm a code, for example `SWAT-F03`. Do not write the farmer's name in the file.

## For each plant: 3 to 5 photos

1. **Whole plant**, 1 to 2 metres away.
2. **Sick part**, 20 to 40 cm away. It should fill about half of the photo. This is the most important one.
3. **Close-up**, 10 to 15 cm away. Tap on the sick spot so that it is sharp.
4. **Underside of the leaf**, if you can. Some diseases show there first, for example downy mildew.
5. **Other sick parts**: stem, fruit, tuber, ear.

Then go to another plant, at least 5 steps away. Take photos of **no more than 10 plants per farm** for
each disease, and then go to another farm. Many farms are better than many photos.

## Angle, light and background

- Take one photo from above, and one from the side.
- Best light: morning or late afternoon, or a cloudy day. In strong sun, make shade with your body.
- Also take some photos in hard light and at midday. Farmers will do this too.
- Leave the leaf on the plant. Keep the real background: soil, other leaves, a hand.
- Do not put the leaf on paper, and do not wash it.
- Look at the photo. If it is blurry or dark, take it again.

## What to photograph

- **Sick plants at every stage**: first small spots, middle and very sick.
- **Healthy plants** on the same farms, on the same day. Otherwise the model learns the farm, not the disease.
- **Other problems**: insects, dry leaves, lack of fertilizer, spray damage, and diseases that are not
  in our list. These become `unknown` photos and are very important.
- **Growth stage**: young plant, flowering, fruit or grain, near harvest.
- Use different phones if you can, cheap ones too.

## Where to look

| Crop | Look at |
|---|---|
| Wheat | upper leaves, stem, ear |
| Maize | lower and middle leaves, cob, lower stem |
| Tomato | lower leaves first, underside, stem, fruit |
| Potato | leaves and underside, lower stem, washed and unwashed tubers |
| Onion | whole leaf from tip to bulb, flower stalk |
| Peach | young leaves, twigs, ripe fruit |
| Citrus | both sides of the leaf, twigs, fruit, the whole tree |
| Chilli | young leaves at the top, underside, green and red fruit |

## Write this down for every plant

| What | Example |
|---|---|
| Photo names | `IMG_0012` to `IMG_0015` |
| Date | 2027-03-14 |
| District and village | Swat, Kabal |
| Farm code (`location_id`) | SWAT-F03 |
| Plant code (`plant_id`) | SWAT-F03-P12 |
| Crop and variety, if known | tomato |
| Growth stage | flowering |
| Which part | leaf, underside |
| First idea of the problem | early blight? |
| Weather in the last week | rain on 3 days |
| Sprays used, as the farmer says | none |
| Phone | model name |
| Your name | |

You can keep this list in one sheet. For training it must also have the 7 columns explained in
`README.md`. More columns are allowed.

**Very important:** all photos of one farm need the same farm code, also on a later visit. If the codes
are wrong, the test result looks better than it really is.

## After the trip

- Copy the original files the same day. Do not send them through WhatsApp, because it makes them smaller.
- Keep two copies in private places, not in the GitHub repo. Phone photos can contain the GPS position
  of the farm.
- Give the photos and the list to the agronomist for labelling. Your first idea is not the final label.

## Safety

- Do not enter a field that was just sprayed. Ask the farmer first.
- Wash hands and clean shoes and tools between farms, so that you do not carry diseases.
- **Do not give spray advice.** Tell the farmer to ask an agricultural expert.
