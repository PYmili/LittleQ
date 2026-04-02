package io.github.pymili.littleq.entity.message;

import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.Data;
import lombok.NoArgsConstructor;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;

import java.util.HashMap;
import java.util.Map;

/**
 * 聊天消息实体类.
 * <p>
 * 实现 Spring AI 的 {@link Message} 接口，用于存储历史消息记录.
 * 支持 USER、ASSISTANT、SYSTEM 三种消息类型.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 * @see Message
 * @see MessageType
 */
@Data
@NoArgsConstructor
public class MessageItem implements Message {

    /**
     * 消息类型.
     */
    private MessageType messageType;

    /**
     * 消息内容.
     */
    private String text;

    /**
     * 元数据.
     */
    private Map<String, Object> metadata = new HashMap<>();

    /**
     * Jackson 反序列化构造函数.
     *
     * @param messageType 消息类型
     * @param text 消息内容
     * @param metadata    元数据
     */
    @JsonCreator
    public MessageItem(
            @JsonProperty("messageType") MessageType messageType,
            @JsonProperty("text") String text,
            @JsonProperty("metadata") Map<String, Object> metadata) {
        this.messageType = messageType;
        this.text = text;
        this.metadata = metadata != null ? metadata : new HashMap<>();
    }

    /**
     * 构造函数.
     *
     * @param messageType 消息类型
     * @param content     消息内容
     */
    public MessageItem(MessageType messageType, String content) {
        this.messageType = messageType;
        this.text = content;
    }

    /**
     * 创建用户消息.
     *
     * @param content   消息内容
     * @return 用户消息实例
     */
    public static MessageItem user(String content) {
        return new MessageItem(MessageType.USER, content);
    }

    /**
     * 创建助手消息.
     *
     * @param content   消息内容
     * @return 助手消息实例
     */
    public static MessageItem assistant(String content) {
        return new MessageItem(MessageType.ASSISTANT, content);
    }

    /**
     * 创建系统消息.
     *
     * @param content   消息内容
     * @return 系统消息实例
     */
    public static MessageItem system(String content) {
        return new MessageItem(MessageType.SYSTEM, content);
    }

}