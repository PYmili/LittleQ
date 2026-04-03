package io.github.pymili.littleq.service.ai.impl;

import io.github.pymili.littleq.ai.ToolRegister;
import io.github.pymili.littleq.dto.ai.ChatDTO;
import io.github.pymili.littleq.entity.message.MessageItem;
import io.github.pymili.littleq.service.ai.AiChatService;
import io.github.pymili.littleq.service.ai.AiSession;
import lombok.RequiredArgsConstructor;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.support.ToolCallbacks;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

import java.util.Arrays;
import java.util.List;

/**
 * AI 聊天服务实现类.
 * <p>
 * 实现 AI 对话功能，管理会话历史、工具调用并返回响应.
 * 支持流式响应（SSE）和普通响应两种模式.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@Service
@RequiredArgsConstructor
public class AiChatServiceImpl implements AiChatService {

    /**
     * Spring AI 聊天客户端.
     */
    private final ChatClient chatClient;

    /**
     * AI 会话管理服务.
     */
    private final AiSession aiSession;

    /**
     * 工具注册中心.
     */
    private final ToolRegister toolRegister;

    /**
     * 构建 ChatClient 请求配置.
     * <p>
     * 包含会话验证、历史消息加载和工具回调注册.
     * </p>
     *
     * @param sessionId 会话ID
     * @param message   用户消息
     * @return 配置好的 ChatClient 请求对象
     * @throws IllegalStateException 会话不存在时抛出
     */
    private ChatClient.ChatClientRequestSpec chatClientBuilder(String sessionId, String message) {
        // 校验会话是否存在
        if (!aiSession.existsSession(sessionId)) {
            throw new IllegalStateException("会话不存在，请先创建会话");
        }

        // 加载历史消息作为上下文
        List<Message> historyMessages = aiSession.getMessages(sessionId);

        // 收集所有已注册的工具回调
        ToolCallback[] toolCallbacks = toolRegister.getTools().stream()
                .map(ToolCallbacks::from)
                .flatMap(Arrays::stream)
                .toArray(ToolCallback[]::new);

        // 构建并返回请求配置
        return chatClient.prompt()
                .messages(historyMessages)
                .user(message)
                .toolCallbacks(toolCallbacks);
    }

    /**
     * 执行 AI 流式对话.
     *
     * @param dto 聊天请求 DTO
     * @return SSE 流式响应
     * @throws IllegalStateException 会话不存在时抛出
     */
    @Override
    public Flux<ServerSentEvent<String>> chatToStream(ChatDTO dto) {
        String sessionId = dto.sessionId();

        // 保存用户消息到会话历史
        aiSession.addMessage(sessionId, MessageItem.user(dto.message()));

        // 用于收集 AI 完整回复内容
        StringBuilder fullContent = new StringBuilder();

        // 调用 AI 模型并返回流式响应
        return chatClientBuilder(sessionId, dto.message())
                .stream()
                .content()
                .map(content -> {
                    // 收集每个内容片段
                    fullContent.append(content);
                    return ServerSentEvent.builder(content).build();
                })
                .doOnComplete(() -> {
                    // 响应完成后保存 AI 回复到会话历史
                    aiSession.addMessage(sessionId,
                            MessageItem.assistant(fullContent.toString()));
                });
    }

    /**
     * 执行 AI 普通对话.
     *
     * @param dto 聊天请求 DTO
     * @return 完整的 AI 回复内容
     * @throws IllegalStateException 会话不存在时抛出
     */
    @Override
    public String chat(ChatDTO dto) {
        String sessionId = dto.sessionId();

        // 保存用户消息到会话历史
        aiSession.addMessage(sessionId, MessageItem.user(dto.message()));

        // 调用 AI 模型获取完整回复
        String content = chatClientBuilder(sessionId, dto.message())
                .call()
                .content();

        // 保存 AI 回复到会话历史
        aiSession.addMessage(sessionId, MessageItem.assistant(content));

        return content;
    }
}