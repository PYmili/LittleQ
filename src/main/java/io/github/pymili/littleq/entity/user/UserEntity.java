package io.github.pymili.littleq.entity.user;

import com.baomidou.mybatisplus.annotation.TableName;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.LocalDateTime;

/**
 * 用户实体类.
 * <p>
 * 映射数据库表 {@code users}，存储用户基本信息.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@TableName("users")
public class UserEntity {

    /**
     * 用户ID，主键，自增.
     */
    private Long id;

    /**
     * 用户名，唯一标识.
     */
    private String username;

    /**
     * 密码，加密存储.
     */
    private String password;

    /**
     * 注册时间.
     */
    private LocalDateTime createdAt;

    /**
     * 更新时间.
     */
    private LocalDateTime updatedAt;

}