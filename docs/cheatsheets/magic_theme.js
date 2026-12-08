// Shared by the cheat sheets: colour code blocks, warn about page overflow.
  // Colour the code blocks: comments, keywords, 'L' / "text", numbers.
  const KEYWORDS = /\b(void|bool|int|char|const|if|else|return|while|true|false)\b/g;
  document.querySelectorAll('pre:not(.plain) code').forEach(block => {
    block.innerHTML = block.innerHTML.split('\n').map(line => {
      const cut = line.indexOf('//');
      let code = cut >= 0 ? line.slice(0, cut) : line;
      const comment = cut >= 0 ? line.slice(cut) : '';
      code = code
        .replace(/('[^']*'|"[^"]*")/g, '<span class="s">$1</span>')
        .replace(/\b(\d+)\b/g, '<span class="n">$1</span>')
        .replace(KEYWORDS, '<span class="k">$1</span>');
      return code + (comment ? '<span class="c">' + comment + '</span>' : '');
    }).join('\n');
  });
  // Warn (in the console) if any page overflows.
  document.querySelectorAll('.page').forEach((page, i) => {
    if (page.scrollHeight > page.clientHeight + 1) console.log('OVERFLOW page ' + (i + 1) + ' by ' + (page.scrollHeight - page.clientHeight) + 'px');
  });
