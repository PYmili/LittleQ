package io.github.pymili.littleq.service.ai;

import io.github.pymili.littleq.entity.message.MessageItem;
import org.springframework.ai.chat.messages.Message;

import java.util.List;

/**
 * AI 会话服务接口.
 * <p>
 * 管理聊天会话的创建、查询和消息存储.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
public interface AiSession {

    /**
     * 添加新会话.
     *
     * @param sessionId 会话唯一标识
     * @param userId    用户ID
     * @return 是否添加成功
     */
    boolean addSession(String sessionId, Long userId);

    /**
     * 添加新会话（带标题）.
     *
     * @param sessionId 会话唯一标识
     * @param userId    用户ID
     * @param title     会话标题
     * @return 是否添加成功
     */
    boolean addSession(String sessionId, Long userId, String title);

    /**
     * 检查会话是否存在.
     *
     * @param sessionId 会话唯一标识
     * @return 是否存在
     */
    boolean existsSession(String sessionId);

    /**
     * 获取会话的所有消息.
     *
     * @param sessionId 会话唯一标识
     * @return 消息列表
     */
    List<Message> getMessages(String sessionId);

    /**
     * 向会话添加消息.
     *
     * @param sessionId    会话唯一标识
     * @param messageItem  消息项
     * @return 是否添加成功
     */
    boolean addMessage(String sessionId, MessageItem messageItem);

    /**
     * 清除会话的所有消息.
     *
     * @param sessionId 会话唯一标识
     * @return 是否清除成功
     */
    boolean clearMessages(String sessionId);

}