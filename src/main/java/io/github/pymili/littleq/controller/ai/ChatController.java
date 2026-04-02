package io.github.pymili.littleq.controller.ai;

import cn.dev33.satoken.annotation.SaCheckLogin;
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
 * AI 聊天 Controller.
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

    private final AiChatService aiChatService;

    /**
     * AI 对话接口.
     *
     * @param dto 聊天请求 DTO
     * @return SSE 流式响应
     */
    @PostMapping(produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<ServerSentEvent<String>> chat(@Valid @RequestBody ChatDTO dto) {
        log.debug("聊天请求：{}", dto);
        return aiChatService.chat(dto);
    }

}