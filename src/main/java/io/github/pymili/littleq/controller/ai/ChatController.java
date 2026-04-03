package io.github.pymili.littleq.controller.ai;

import cn.dev33.satoken.annotation.SaCheckLogin;
import io.github.pymili.littleq.common.Results;
import io.github.pymili.littleq.service.ai.AiChatService;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.*;

import io.github.pymili.littleq.dto.ai.ChatDTO;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import reactor.core.publisher.Flux;

/**
 * AI 聊天控制器.
 * <p>
 * 提供 AI 对话相关的 REST API 接口，支持流式响应和普通响应两种模式.
 * 所有接口需要用户登录后访问.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@Slf4j
@SaCheckLogin
@RestController
@RequiredArgsConstructor
@RequestMapping("/ai/chat")
public class ChatController {

    /**
     * AI 聊天服务.
     */
    private final AiChatService aiChatService;

    /**
     * AI 流式对话接口.
     * <p>
     * 使用 SSE（Server-Sent Events）技术实现实时流式响应，
     * 适用于需要逐步显示 AI 回复的场景.
     * </p>
     *
     * @param dto 聊天请求 DTO
     * @return SSE 流式响应
     */
    @PostMapping(produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<ServerSentEvent<String>> chatFlux(@Valid @RequestBody ChatDTO dto) {
        log.debug("聊天请求：{}", dto);
        return aiChatService.chatToStream(dto);
    }

    /**
     * AI 普通对话接口.
     * <p>
     * 同步等待 AI 完整回复后返回，适用于需要一次性获取完整响应的场景.
     * </p>
     *
     * @param dto 聊天请求 DTO
     * @return 完整的 AI 回复内容
     */
    @PostMapping("/context")
    public Results<String> chat(@Valid @RequestBody ChatDTO dto) {
        return Results.ok(aiChatService.chat(dto));
    }

}