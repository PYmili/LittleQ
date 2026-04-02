package io.github.pymili.littleq.service.ai;

import io.github.pymili.littleq.dto.ai.ChatDTO;
import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;

/**
 * AI 聊天服务接口.
 * <p>
 * 提供 AI 对话功能，支持 SSE 流式响应.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
public interface AiChatService {

    /**
     * 执行 AI 对话.
     *
     * @param dto 聊天请求 DTO
     * @return SSE 流式响应
     */
    Flux<ServerSentEvent<String>> chat(ChatDTO dto);

}