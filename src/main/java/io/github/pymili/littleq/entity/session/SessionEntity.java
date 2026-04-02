package io.github.pymili.littleq.entity.session;

import com.baomidou.mybatisplus.annotation.TableName;
import com.baomidou.mybatisplus.extension.handlers.JacksonTypeHandler;
import com.baomidou.mybatisplus.annotation.TableField;
import io.github.pymili.littleq.entity.message.MessageItem;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.LocalDateTime;
import java.util.List;

/**
 * 会话实体类.
 * <p>
 * 映射数据库表 {@code sessions}，记录用户的聊天会话.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@TableName(value = "sessions", autoResultMap = true)
public class SessionEntity {

    /**
     * 会话ID，主键，自增.
     */
    private Long id;

    /**
     * 会话唯一标识（UUID）.
     */
    private String sessionId;

    /**
     * 所属用户ID.
     */
    private Long userId;

    /**
     * 会话标题.
     */
    private String title;

    /**
     * 历史消息记录.
     * <p>
     * 存储聊天历史，格式为 JSON 数组.
     * </p>
     */
    @TableField(typeHandler = JacksonTypeHandler.class)
    private List<MessageItem> messages;

    /**
     * 创建时间.
     */
    private LocalDateTime createdAt;

    /**
     * 最后活跃时间.
     */
    private LocalDateTime updatedAt;

}