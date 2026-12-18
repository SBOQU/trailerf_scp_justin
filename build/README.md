# Montage du trailer

```
pip install pillow numpy pyyaml
python3 build/make_trailer.py trailer_SCP_apercu_720p.mp4 sortie.mp4
# aperçu d'images fixes : ... --frames 45,67,82  (écrit dans $TRAILER_WORK, /tmp/w par défaut)
```

- La musique vient de l'audio de l'aperçu, découpée mesure par mesure (70 BPM, 1 mesure = 3.4275 s).
- Les plans du couloir/bureau/couloir rouge sont extraits de l'aperçu (`still_17.png`, `still_24.png`, `still_31.png` dans `$TRAILER_WORK`).
- Polices : Bebas Neue et Oswald (licence OFL, Google Fonts).
- Les cartes d'accès, Antidouleurs, Adrénaline et FSP-9 n'ont pas d'icône dans `dfg/` : elles sont dessinées par le script.
