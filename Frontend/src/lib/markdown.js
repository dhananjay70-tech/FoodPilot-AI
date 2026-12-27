// The small Markdown subset assistant replies use, parsed to plain data so it
// is rendered as React elements (never as HTML).

export function parseInline(text) {
  return String(text)
    .split(/(\*\*[^*\n]+\*\*|`[^`\n]+`|\*[^*\s][^*\n]*\*)/)
    .filter(Boolean)
    .map((part) => {
      if (part.length > 4 && part.startsWith('**') && part.endsWith('**')) return { type: 'bold', text: part.slice(2, -2) }
      if (part.length > 2 && part.startsWith('`') && part.endsWith('`')) return { type: 'code', text: part.slice(1, -1) }
      if (part.length > 2 && part.startsWith('*') && part.endsWith('*')) return { type: 'italic', text: part.slice(1, -1) }
      return { type: 'text', text: part }
    })
}

export function parseBlocks(source) {
  const blocks = []
  let code = null
  let open = null // paragraph or list being collected
  const close = () => { if (open) blocks.push(open); open = null }
  const add = (type, line) => {
    if (open?.type !== type) { close(); open = { type, lines: [] } }
    open.lines.push(line)
  }
  for (const line of String(source ?? '').split(/\r?\n/)) {
    if (/^\s*```/.test(line)) {
      if (code) { blocks.push(code); code = null } else { close(); code = { type: 'code', lines: [] } }
      continue
    }
    if (code) { code.lines.push(line); continue }
    let m
    if (!line.trim()) close()
    else if ((m = line.match(/^\s*#{1,4}\s+(.*)$/))) { close(); blocks.push({ type: 'heading', lines: [m[1]] }) }
    else if ((m = line.match(/^\s*[-*•]\s+(.*)$/))) add('ul', m[1])
    else if ((m = line.match(/^\s*(\d+)[.)]\s+(.*)$/))) {
      add('ol', m[2])
      open.start ??= Number(m[1])
    } else add('p', line)
  }
  close()
  if (code) blocks.push(code)
  return blocks
}
