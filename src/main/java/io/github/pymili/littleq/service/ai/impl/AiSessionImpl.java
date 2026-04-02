package io.github.pymili.littleq.service.ai.impl;

import io.github.pymili.littleq.entity.message.MessageItem;
import io.github.pymili.littleq.entity.session.SessionEntity;
import io.github.pymili.littleq.service.ai.AiSession;
import io.github.pymili.littleq.service.session.SessionService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.ai.chat.messages.*;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.List;

/**
 * AI 会话服务实现类.
 * <p>
 * 管理聊天会话的持久化和消息存储.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class AiSessionImpl implements AiSession {

    private final SessionService sessionService;

    /**
     * 将 MessageItem 转换为 Spring AI Message.
     *
     * @param item 消息项
     * @return Spring AI 消息对象
     */
    private Message createMessage(MessageItem item) {
        return switch (MessageType.valueOf(item.getMessageType().name())) {
            case USER -> new UserMessage(item.getText());
            case ASSISTANT -> new AssistantMessage(item.getText());
            case SYSTEM -> new SystemMessage(item.getText());
            case TOOL -> ToolResponseMessage.builder()
                    .metadata(item.getMetadata())
                    .build();
        };
    }

    /**
     * 添加新会话.
     *
     * @param sessionId 会话唯一标识
     * @param userId    用户ID
     * @return 是否添加成功
     */
    @Override
    public boolean addSession(String sessionId, Long userId) {
        return addSession(sessionId, userId, null);
    }

    /**
     * 添加新会话（带标题）.
     *
     * @param sessionId 会话唯一标识
     * @param userId    用户ID
     * @param title     会话标题
     * @return 是否添加成功
     */
    @Override
    public boolean addSession(String sessionId, Long userId, String title) {
        if (this.existsSession(sessionId)) {
            log.warn("会话ID{}已存在！", sessionId);
            return true;
        }
        return sessionService.save(SessionEntity.builder()
                .sessionId(sessionId)
                .userId(userId)
                .title(title)
                .messages(List.of())
                .build());
    }

    /**
     * 检查会话是否存在.
     *
     * @param sessionId 会话唯一标识
     * @return 是否存在
     */
    @Override
    public boolean existsSession(String sessionId) {
        return sessionService.lambdaQuery()
                .eq(SessionEntity::getSessionId, sessionId)
                .exists();
    }

    /**
     * 获取会话的所有消息.
     *
     * @param sessionId 会话唯一标识
     * @return 消息列表
     * @throws RuntimeException 会话不存在时抛出
     */
    @Override
    public List<Message> getMessages(String sessionId) {
        SessionEntity entity = sessionService.lambdaQuery()
                .eq(SessionEntity::getSessionId, sessionId)
                .one();
        if (entity == null) {
            throw new RuntimeException("会话 " + sessionId + " 不存在。");
        }
        return entity.getMessages()
                .stream()
                .map(this::createMessage)
                .toList();
    }

    /**
     * 向会话添加消息.
     *
     * @param sessionId    会话唯一标识
     * @param messageItem  消息项
     * @return 是否添加成功
     * @throws RuntimeException 会话不存在时抛出
     */
    @Override
    public boolean addMessage(String sessionId, MessageItem messageItem) {
        SessionEntity one = sessionService.lambdaQuery()
                .eq(SessionEntity::getSessionId, sessionId)
                .one();
        if (one == null) {
            throw new RuntimeException("会话ID" + sessionId + "不存在！");
        }

        List<MessageItem> messages = one.getMessages();
        if (messages == null) {
            messages = new ArrayList<>();
        }
        messages.add(messageItem);
        one.setMessages(messages);

        return sessionService.updateById(one);
    }

    /**
     * 清除会话的所有消息.
     *
     * @param sessionId 会话唯一标识
     * @return 是否清除成功
     * @throws RuntimeException 会话不存在时抛出
     */
    @Override
    public boolean clearMessages(String sessionId) {
        SessionEntity entity = sessionService.lambdaQuery()
                .eq(SessionEntity::getSessionId, sessionId)
                .one();
        if (entity == null) {
            throw new RuntimeException("会话ID" + sessionId + "不存在！");
        }

        entity.setMessages(new ArrayList<>());
        log.info("清除会话 {} 的所有消息", sessionId);
        return sessionService.updateById(entity);
    }

}