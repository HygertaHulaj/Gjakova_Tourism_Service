# Mobile map interactions

Keep Map, 3D and List in the existing mode selector. The selected place and category stay in the route query. In city mode, tapping the bridge opens the existing scrollable place preview at the bottom of the map. A text button provides the same selection without precise pointing. The detail viewer returns to the same camera.

Test the full journey in Albanian and English at narrow widths and on physical iOS and Android devices. Check focus restoration, touch rotation, pinch zoom, navigation while the preview is open, readable attribution and GPU recovery. Follow up with draggable sheet heights, keyboard focus management in the detail panel and a measured memory budget on lower-end devices.

The current city view has a searchable place list, overview and landmark camera positions, fullscreen control, a collapsible mobile preview and reduced-motion transitions. The map instance stays mounted during detail viewing. The desktop and touch-emulated checks exercise the same public routes. Physical-device gesture quality, GPU limits and sustained battery use remain acceptance items.

## Redesign (November 2026)

The phone map is now a full-height canvas with a compact search pill, a filters button, an icon-only 2D/3D/List switch and a right-hand control rail. A single bottom sheet (peek or expanded) holds the place, event, tour, filters or saved stops, and replaces whatever was open. Its handle is a button: drag it, tap it or use it from the keyboard. Dragging the sheet down from peek closes it. The camera keeps the selected pin above the sheet. See IMPLEMENTATION_PROGRESS.md, section "Map page redesign".
