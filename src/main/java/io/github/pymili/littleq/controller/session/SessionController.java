package io.github.pymili.littleq.controller.session;

import cn.dev33.satoken.annotation.SaCheckLogin;
import cn.dev33.satoken.stp.StpUtil;
import io.github.pymili.littleq.common.Results;
import io.github.pymili.littleq.dto.session.SessionCreateDTO;
import io.github.pymili.littleq.dto.session.SessionUpdateDTO;
import io.github.pymili.littleq.entity.session.SessionEntity;
import io.github.pymili.littleq.service.ai.AiSession;
import io.github.pymili.littleq.service.session.SessionService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Size;
import lombok.RequiredArgsConstructor;
import org.springframework.ai.chat.messages.Message;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * 会话 Controller.
 * <p>
 * 提供会话的 CRUD 操作接口.
 * 所有接口需要登录后访问.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@SaCheckLogin
@RestController
@RequiredArgsConstructor
@RequestMapping("/session")
public class SessionController {

    private final AiSession aiSession;
    private final SessionService sessionService;

    /**
     * 获取当前用户ID.
     *
     * @return 当前登录用户ID
     */
    private Long getCurrentUserId() {
        return StpUtil.getLoginIdAsLong();
    }

    /**
     * 获取会话消息列表.
     *
     * @param sessionId 会话ID
     * @return 消息列表
     */
    @GetMapping("/{sessionId}")
    public Results<List<Message>> getMessages(
            @Size(max = 64, message = "sessionId长度不能超过64个字符")
            @PathVariable String sessionId) {
        if (!aiSession.existsSession(sessionId)) {
            return Results.fail(404, "会话不存在");
        }
        return Results.ok(aiSession.getMessages(sessionId));
    }

    /**
     * 获取当前用户所有会话列表.
     *
     * @return 会话列表
     */
    @GetMapping("/list")
    public Results<List<SessionEntity>> listByUser() {
        Long userId = getCurrentUserId();
        List<SessionEntity> sessions = sessionService.lambdaQuery()
                .eq(SessionEntity::getUserId, userId)
                .orderByDesc(SessionEntity::getUpdatedAt)
                .list();
        return Results.ok(sessions);
    }

    /**
     * 创建会话.
     *
     * @param dto 创建请求
     * @return 创建结果
     */
    @PostMapping
    public Results<Void> create(@Valid @RequestBody SessionCreateDTO dto) {
        Long userId = getCurrentUserId();
        // 检查会话是否已存在
        if (aiSession.existsSession(dto.getSessionId())) {
            return Results.fail(409, "会话已存在");
        }
        // 创建会话，使用当前登录用户ID
        boolean success = aiSession.addSession(dto.getSessionId(), userId, dto.getTitle());
        if (!success) {
            return Results.fail(500, "创建失败");
        }
        return Results.ok();
    }

    /**
     * 更新会话标题.
     *
     * @param sessionId 会话ID
     * @param dto       更新请求
     * @return 更新结果
     */
    @PutMapping("/{sessionId}")
    public Results<Void> update(
            @Size(max = 64, message = "sessionId长度不能超过64个字符")
            @PathVariable String sessionId,
            @Valid @RequestBody SessionUpdateDTO dto) {
        Long userId = getCurrentUserId();
        // 验证会话是否存在且属于该用户
        SessionEntity session = sessionService.lambdaQuery()
                .eq(SessionEntity::getSessionId, sessionId)
                .eq(SessionEntity::getUserId, userId)
                .one();
        if (session == null) {
            return Results.fail(404, "会话不存在或无权限");
        }
        // 更新标题
        boolean success = sessionService.lambdaUpdate()
                .eq(SessionEntity::getSessionId, sessionId)
                .set(SessionEntity::getTitle, dto.getTitle())
                .update();
        return success ? Results.ok() : Results.fail(500, "更新失败");
    }

    /**
     * 删除会话.
     *
     * @param sessionId 会话ID
     * @return 删除结果
     */
    @DeleteMapping("/{sessionId}")
    public Results<Void> delete(
            @Size(max = 64, message = "sessionId长度不能超过64个字符")
            @PathVariable String sessionId) {
        Long userId = getCurrentUserId();
        // 验证会话是否存在且属于该用户
        SessionEntity session = sessionService.lambdaQuery()
                .eq(SessionEntity::getSessionId, sessionId)
                .eq(SessionEntity::getUserId, userId)
                .one();
        if (session == null) {
            return Results.fail(404, "会话不存在或无权限");
        }
        // 删除会话
        boolean success = sessionService.lambdaUpdate()
                .eq(SessionEntity::getSessionId, sessionId)
                .remove();
        return success ? Results.ok() : Results.fail(500, "删除失败");
    }

    /**
     * 清除会话消息.
     * <p>
     * 清除指定会话的所有历史消息，保留会话本身.
     * </p>
     *
     * @param sessionId 会话ID
     * @return 清除结果
     */
    @DeleteMapping("/{sessionId}/messages")
    public Results<Void> clearMessages(
            @Size(max = 64, message = "sessionId长度不能超过64个字符")
            @PathVariable String sessionId) {
        Long userId = getCurrentUserId();
        // 验证会话是否存在且属于该用户
        SessionEntity session = sessionService.lambdaQuery()
                .eq(SessionEntity::getSessionId, sessionId)
                .eq(SessionEntity::getUserId, userId)
                .one();
        if (session == null) {
            return Results.fail(404, "会话不存在或无权限");
        }
        // 清除消息
        boolean success = aiSession.clearMessages(sessionId);
        return success ? Results.ok() : Results.fail(500, "清除失败");
    }

}