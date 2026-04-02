package io.github.pymili.littleq.dto.ai;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

/**
 * AI 聊天请求 DTO.
 * <p>
 * 封装用户发送给 AI 的消息及会话信息.
 * </p>
 *
 * @param sessionId 会话唯一标识
 * @param message   用户消息内容
 * @param userId    用户ID
 * @author pymili
 * @since 1.0.0
 */
public record ChatDTO(
        // 用户消息内容
        @NotBlank String message,

        // 会话唯一标识（uuid）
        @NotBlank @Size(max = 64, message = "sessionId长度不能超过64个字符")
        String sessionId,

        // 用户ID
        @NotBlank String userId
) {
}