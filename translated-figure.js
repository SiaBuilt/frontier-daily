// Draw the verified Chinese text independently. The source photo is never painted over.
function translatedFigure(info) {
  const spec = info.figure;
  const width = window.innerWidth < 500 ? 548 : 640, margin = 30, right = width - margin;
  const ink = '#1a201e', body = '#343c38', accent = '#bb491b', rule = '#d9dcd6';
  const family = '"PingFang SC","Microsoft YaHei",system-ui,sans-serif';
  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;
  // Measure first so text never runs off the bottom, even with fallback fonts.
  const ops = [];
  let y = 24;
  function box(x, top, w, h, color) {
    ops.push(() => {ctx.fillStyle = color; ctx.fillRect(x, top, w, h)});
  }
  function text(value, x, top, size, weight = 400, color = ink, align = 'left'){
    ops.push(() => {
      ctx.fillStyle = color; ctx.font = weight + ' ' + size + 'px ' + family;
      ctx.textAlign = align; ctx.fillText(value, x, top + size, (align === 'right' ? x-margin : right+size-x));
    });
  }
  function paragraph(value, x, size, weight = 400, color = body) {
    const leading = Math.ceil(size * 1.48);
    ctx.font = weight + ' ' + size + 'px ' + family;
    let line = '';
    const tokens = value.match(/\d+(?:\.\d+)? (?:美元|分钟|小时|个)|[A-Za-z0-9]+(?:[.,:/-][a-zA-Z0-9]+)*|./gu) || [];
    for (const token of tokens) {
      if (line && ctx.measureText(line+token).width > right-x && !/^[，。！？、：）”]/.test(token)) {
        text(line.trim(), x, y, size, weight, color);
        y += leading;
        line = '';
      }
      line += token;
    }
    if (line.trim()) {text(line.trim(), x, y, size, weight, color); y += leading}
  }
  box(margin,y+3,5,20,'#ea692e');
  text('Frontier',margin+14,y,20,700);
  text('中文译图',right,y,17,500,accent,'right');
  y+=42;
  paragraph(spec.title,margin,34,700,ink);
  if (spec.subtitle) paragraph(spec.subtitle,margin,20,400,body);
  for (const index of spec.sections) {
    const part = info.sections[index];
    y+=22;
    box(margin,y,right-margin,1,rule);
    y+=14;
    paragraph(part.title,margin,24,650,ink);
    y+=5;
    for (const line of part.lines) {
      const score = line.match(/^(\d+) 分　(.+?。)(.+)$/u);
      const numbered = line.match(/^(\d+)(?:　|\. )(.+)$/u);
      if (score) {
        y+=12;
        text(score[1],margin,y-3,32,700,accent);
        text('/10',margin+23,y+7,17,500,body);
        paragraph(score[2].slice(0,-1),margin+72,22,600,ink);
        paragraph(score[3],margin+72,21);
        y+=11;
      } else if (numbered) {
        y+=6;
        text(numbered[1].padStart(2,'0'),margin,y,20,600,accent);
        const first = numbered[2].indexOf('。');
        if (first>0 && first<numbered[2].length-1) {
          paragraph(numbered[2].slice(0,first+1),margin+42,22,600,ink);
          paragraph(numbered[2].slice(first+1),margin+42,21);
          y+=10;
        } else paragraph(numbered[2],margin+42,22);
      } else {
        y+=6;
        paragraph(line,margin,22);
      }
    }
  }
  y+=22;
  box(margin,y,right-margin,1,rule);
  y+=15;
  paragraph(spec.credit,margin,17,500,'#59615c');
  y+=24;
  const scale = Math.min(2,8192/y,Math.sqrt(14000000/(width*y)));
  if (scale < 1) return null;
  canvas.width = Math.ceil(width*scale);
  canvas.height = Math.ceil(y*scale);
  ctx.scale(scale,scale);
  ctx.fillStyle = '#fcfcf9';
  ctx.fillRect(0,0,width,y);
  ops.forEach(draw => draw());
  return canvas;
}
