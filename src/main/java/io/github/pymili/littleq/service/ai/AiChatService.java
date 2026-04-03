package io.github.pymili.littleq.service.ai;

import io.github.pymili.littleq.dto.ai.ChatDTO;
import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;

/**
 * AI 聊天服务接口.
 * <p>
 * 提供 AI 对话功能的核心接口，支持流式响应和普通响应两种模式.
 * 流式响应适用于实时显示场景，普通响应适用于批量处理场景.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
public interface AiChatService {

    /**
     * 执行 AI 流式对话.
     * <p>
     * 使用 SSE 技术逐步返回 AI 生成的回复内容，
     * 同时自动保存用户消息和 AI 回复到会话历史.
     * </p>
     *
     * @param dto 聊天请求 DTO
     * @return SSE 流式响应
     */
    Flux<ServerSentEvent<String>> chatToStream(ChatDTO dto);

    /**
     * 执行 AI 普通对话.
     * <p>
     * 同步等待 AI 生成完整回复后一次性返回，
     * 同时自动保存用户消息和 AI 回复到会话历史.
     * </p>
     *
     * @param dto 聊天请求 DTO
     * @return 完整的 AI 回复内容
     */
    String chat(ChatDTO dto);

}