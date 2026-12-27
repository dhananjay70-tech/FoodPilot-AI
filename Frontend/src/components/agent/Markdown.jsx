import { Fragment } from 'react'
import { parseBlocks, parseInline } from '../../lib/markdown'

const TAG = { bold: 'strong', italic: 'em', code: 'code' }

function inline(text) {
  return parseInline(text).map((part, i) => {
    const Tag = TAG[part.type] || Fragment
    return <Tag key={i}>{part.text}</Tag>
  })
}

export default function Markdown({ text, lang }) {
  return (
    <div className="md" lang={lang === 'hi' ? 'hi' : undefined}>
      {parseBlocks(text).map((b, i) => {
        if (b.type === 'code') return <pre key={i}><code>{b.lines.join('\n')}</code></pre>
        if (b.type === 'heading') return <h4 key={i}>{inline(b.lines[0])}</h4>
        if (b.type === 'ul' || b.type === 'ol') {
          const List = b.type
          return (
            <List key={i} start={b.start}>
              {b.lines.map((l, j) => <li key={j}>{inline(l)}</li>)}
            </List>
          )
        }
        return <p key={i}>{inline(b.lines.join('\n'))}</p>
      })}
    </div>
  )
}
