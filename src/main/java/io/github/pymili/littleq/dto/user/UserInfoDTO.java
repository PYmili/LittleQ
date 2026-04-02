package io.github.pymili.littleq.dto.user;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

/**
 * 用户信息响应 DTO.
 * <p>
 * 返回给客户端的用户信息，不包含敏感字段（如密码）.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class UserInfoDTO {

    /**
     * 用户ID.
     */
    private Long id;

    /**
     * 用户名.
     */
    private String username;

    /**
     * Sa-Token 令牌.
     */
    private String token;

}