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

- 每个 `data:` 后是一小块内容，需**实时接收并显示**
- **空 `data:` 行**表示换行符 `\n`
- `\n\n` 是 SSE 消息分隔符，不是内容

## 流式接收实现

### 鸿蒙平台关键配置

**重要**：鸿蒙平台必须设置 `enableChunked: true` 才能触发 `onChunkReceived`！

```js
const requestTask = uni.request({
  url: url,
  method: 'POST',
  data: { message },
  header: {
    'Content-Type': 'application/json',
    'Accept': 'text/event-stream'
  },
  enableChunked: true, // ⚠️ 鸿蒙必须设置！否则 onChunkReceived 不触发
  responseType: 'text',
  timeout: 120000
})
```

### onChunkReceived 监听

App 端（Android/iOS/鸿蒙）使用 `requestTask.onChunkReceived` 实现真正的流式接收：

```js
// #ifdef APP || APP-PLUS || APP-HARMONY
if (requestTask.onChunkReceived) {
  requestTask.onChunkReceived((response) => {
    // 将 ArrayBuffer 转为字符串
    const chunk = String.fromCharCode.apply(null, new Uint8Array(response.data))

    // 解析 SSE 数据
    const results = parseSSEChunk(chunk)
    for (const result of results) {
      onMessage(result.content)  // 实时回调
    }
  })
}
// #endif
```

## 平台兼容性

### 鸿蒙平台

- `rich-text` 会压缩连续空格，需添加 `space="nbsp"` 属性
- 不支持外部 CSS，Markdown 需使用内联样式
- 支持 `onChunkReceived` 流式接收

### 解决方案

使用 `kux-marked` 插件解析 Markdown，解析后通过正则添加内联样式：

```js
import { useMarked } from '@/uni_modules/kux-marked'
const marked = useMarked()

const html = await marked.parse(text, { gfm: true, breaks: true })
// 正则替换添加 style 属性
```