// Lo que le falta a jsdom para montar una vista de ProseMirror (medidas de la pantalla): ceros.
const rect = () => ({ x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) });
const lista = () => Object.assign([], { item: () => null }) as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = rect as unknown as () => DOMRect;
Range.prototype.getClientRects = lista;
Element.prototype.getClientRects = lista;
Element.prototype.scrollIntoView = () => {};
document.elementFromPoint = () => null;
