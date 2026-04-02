package io.github.pymili.littleq.service.ai.impl;

import io.github.pymili.littleq.dto.ai.ChatDTO;
import io.github.pymili.littleq.entity.message.MessageItem;
import io.github.pymili.littleq.service.ai.AiChatService;
import io.github.pymili.littleq.service.ai.AiSession;
import lombok.RequiredArgsConstructor;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.Message;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

import java.util.List;

/**
 * AI 聊天服务实现类.
 * <p>
 * 实现 AI 对话功能，管理会话历史并返回流式响应.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@Service
@RequiredArgsConstructor
public class AiChatServiceImpl implements AiChatService {

    private final ChatClient chatClient;

    private final AiSession aiSession;

    /**
     * 执行 AI 对话.
     *
     * @param dto 聊天请求 DTO
     * @return SSE 流式响应
     * @throws IllegalStateException 会话不存在时抛出
     */
    @Override
    public Flux<ServerSentEvent<String>> chat(ChatDTO dto) {
        String sessionId = dto.sessionId();

        // 校验会话是否存在（必须先调用创建会话接口）
        if (!aiSession.existsSession(sessionId)) {
            throw new IllegalStateException("会话不存在，请先创建会话");
        }

        // 加载历史消息作为上下文
        List<Message> historyMessages = aiSession.getMessages(sessionId);

        // 保存用户消息
        aiSession.addMessage(sessionId, MessageItem.user(dto.message()));

        // 用于收集 AI 完整回复
        StringBuilder fullContent = new StringBuilder();

        // 调用 AI 模型，返回流式响应
        return chatClient.prompt()
                .messages(historyMessages)
                .user(dto.message())
                .stream()
                .content()
                .map(content -> {
                    fullContent.append(content);
                    return ServerSentEvent.builder(content).build();
                })
                .doOnComplete(() -> {
                    // 6. 响应完成后保存助手消息
                    aiSession.addMessage(sessionId,
                            MessageItem.assistant(fullContent.toString()));
                });
    }

}