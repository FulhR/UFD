"""Measured alpha energies (MeV) and log10 of half-lives (s): 44 nuclei.

Table 1 of the study of alpha decay for Z = 118 to 120 in Chinese Physics C 46 (2022), article CPC-2021-0547,
which collects published experiments. Copied through a text reader; the source has the last word.
"""
Z = {"Sg": 106, "Bh": 107, "Hs": 108, "Mt": 109, "Ds": 110, "Rg": 111, "Cn": 112, "Nh": 113,
     "Fl": 114, "Mc": 115, "Lv": 116, "Ts": 117, "Og": 118}
TEXT = """269Sg 8.54 2.924|271Sg 8.67 1.982|270Bh 9.06 1.785|271Bh 9.42 0.176|272Bh 9.21 1.025|274Bh 8.94 1.643
273Hs 9.67 -0.292|275Hs 9.45 -0.699|274Mt 10.20 -0.357|275Mt 10.48 -1.699|276Mt 10.10 -0.284|278Mt 9.58 0.653
277Ds 10.71 -2.456|279Ds 9.85 -0.538|281Ds 8.85 1.104|278Rg 10.85 -2.377|279Rg 10.53 -1.046|280Rg 9.91 0.623
281Rg 9.41 1.230|282Rg 9.16 2.000|281Cn 10.45 -0.745|283Cn 9.66 0.623|285Cn 9.32 1.447|282Nh 10.78 -1.137
283Nh 10.38 -1.125|284Nh 10.12 -0.013|285Nh 10.01 0.623|286Nh 9.79 0.978|285Fl 10.56 -1.000|286Fl 10.35 -0.921
287Fl 10.17 -0.319|288Fl 10.07 -0.180|289Fl 9.98 0.279|287Mc 10.76 -1.432|288Mc 10.65 -0.759|289Mc 10.49 -0.481
290Mc 10.41 -0.187|290Lv 11.00 -2.081|291Lv 10.89 -1.721|292Lv 10.78 -1.886|293Lv 10.71 -1.244|293Ts 11.32 -1.658
294Ts 11.18 -1.292|294Og 11.82 -3.237"""
DATA = {}
for item in TEXT.replace("\n", "|").split("|"):
    name, q, t = item.split()
    a, z = int(name[:3]), Z[name[3:]]
    DATA[z, a-z] = (float(q), float(t))
