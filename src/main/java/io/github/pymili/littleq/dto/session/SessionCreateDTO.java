package io.github.pymili.littleq.dto.session;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.Data;

/**
 * 创建会话请求 DTO.
 *
 * @author pymili
 * @since 1.0.0
 */
@Data
public class SessionCreateDTO {

    /**
     * 会话唯一标识（UUID）.
     */
    @NotBlank(message = "sessionId不能为空")
    @Size(max = 64, message = "sessionId长度不能超过64个字符")
    private String sessionId;

    /**
     * 会话标题（可选）.
     */
    @Size(max = 255, message = "标题长度不能超过255个字符")
    private String title;

}