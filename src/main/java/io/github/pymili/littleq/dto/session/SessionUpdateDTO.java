package io.github.pymili.littleq.dto.session;

import jakarta.validation.constraints.Size;
import lombok.Data;

/**
 * 更新会话请求 DTO.
 *
 * @author pymili
 * @since 1.0.0
 */
@Data
public class SessionUpdateDTO {

    /**
     * 会话标题.
     */
    @Size(max = 255, message = "标题长度不能超过255个字符")
    private String title;

}