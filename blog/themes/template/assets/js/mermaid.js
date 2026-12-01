// Mermaid diagrams, themed with the site's color tokens.
// Loaded only on pages with a diagram, after the modulepreload link in baseof.html.
(async function () {
  "use strict";

  const source = document.querySelector("link[data-mermaid]");
  const { default: mermaid } = await import(source.href);

  const style = getComputedStyle(document.documentElement);
  const token = (name) => style.getPropertyValue("--" + name).trim();

  const fontSize = parseFloat(style.fontSize) * 1.5 + "px";

  const paper = token("color-paper");
  const node = token("color-stone");
  const nodeBorder = token("color-stone-dark");
  const ink = token("color-ink");
  const line = token("color-muted");
  const accent = token("color-link");
  const noteBg = token("color-stone-deep");
  const noteBorder = token("color-stone-mid");

  // Every flowchart and sequence variable is set, so Mermaid derives few colors of its own.
  mermaid.initialize({
    startOnLoad: false,
    theme: "base",
    themeVariables: {
      fontFamily: token("font-text"),
      fontSize: fontSize,
      background: paper,
      mainBkg: node,
      primaryColor: node,
      primaryBorderColor: nodeBorder,
      primaryTextColor: ink,
      secondaryColor: paper,
      secondaryBorderColor: accent,
      secondaryTextColor: ink,
      tertiaryColor: paper,
      tertiaryBorderColor: nodeBorder,
      tertiaryTextColor: ink,
      textColor: ink,
      lineColor: line,
      noteBkgColor: noteBg,
      noteBorderColor: noteBorder,
      noteTextColor: ink,
      errorBkgColor: noteBg,
      errorTextColor: ink,
      nodeBorder: nodeBorder,
      nodeTextColor: ink,
      clusterBkg: paper,
      clusterBorder: accent,
      defaultLinkColor: line,
      titleColor: ink,
      edgeLabelBackground: paper,
      actorBkg: node,
      actorBorder: nodeBorder,
      actorTextColor: ink,
      actorLineColor: line,
      signalColor: line,
      signalTextColor: ink,
      labelBoxBkgColor: node,
      labelBoxBorderColor: nodeBorder,
      labelTextColor: ink,
      loopTextColor: ink,
      activationBkgColor: node,
      activationBorderColor: nodeBorder,
      sequenceNumberColor: paper,
    },
  });
  mermaid.run();
})();
