# SSE 解析与 Markdown 渲染

## SSE 格式说明

后端采用逐块发送，格式如下：

```
data:你好
data:！
data:
data:
data:我是
```

- 每个 `data:` 后是一小块内容，需**合并成一条完整消息**
- **空 `data:` 行**表示换行符 `\n`
- `\n\n` 是 SSE 消息分隔符，不是内容

## 核心解析逻辑

```js
const parseSSEData = (text) => {
  let fullContent = ''
  for (const line of text.split('\n')) {
    if (line.startsWith('data:')) {
      const content = line.slice(5)
      fullContent += content === '' ? '\n' : content
    }
  }
  return fullContent
}
```

## 平台兼容性

### 鸿蒙平台

- `rich-text` 会压缩连续空格，需添加 `space="nbsp"` 属性
- 不支持外部 CSS，Markdown 需使用内联样式

### 解决方案

使用 `kux-marked` 插件解析 Markdown，解析后通过正则添加内联样式：

```js
import { useMarked } from '@/uni_modules/kux-marked'
const marked = useMarked()

const html = await marked.parse(text, { gfm: true, breaks: true })
// 正则替换添加 style 属性
```