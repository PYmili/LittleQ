package io.github.pymili.littleq.controller.user;

import cn.dev33.satoken.stp.StpUtil;
import io.github.pymili.littleq.common.Results;
import io.github.pymili.littleq.dto.user.UserInfoDTO;
import io.github.pymili.littleq.dto.user.UserLoginDTO;
import io.github.pymili.littleq.dto.user.UserRegisterDTO;
import io.github.pymili.littleq.entity.user.UserEntity;
import io.github.pymili.littleq.service.user.UserService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

/**
 * 用户 Controller.
 * <p>
 * 提供用户注册、登录、登出等接口.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@RestController
@RequiredArgsConstructor
@RequestMapping("/user")
public class UserController {

    private final UserService userService;

    /**
     * 用户注册.
     *
     * @param dto 注册请求
     * @return 注册结果（包含用户信息和 token）
     */
    @PostMapping("/register")
    public Results<UserInfoDTO> register(@Valid @RequestBody UserRegisterDTO dto) {
        UserEntity user = userService.register(dto);
        // 注册成功后自动登录
        StpUtil.login(user.getId());
        // 获取 token
        String token = StpUtil.getTokenValue();
        return Results.ok("注册成功", toUserInfo(user, token));
    }

    /**
     * 用户登录.
     *
     * @param dto 登录请求
     * @return 登录结果（包含用户信息和 token）
     */
    @PostMapping("/login")
    public Results<UserInfoDTO> login(@Valid @RequestBody UserLoginDTO dto) {
        UserEntity user = userService.login(dto);
        // 执行登录
        StpUtil.login(user.getId());
        // 获取 token
        String token = StpUtil.getTokenValue();
        return Results.ok("登录成功", toUserInfo(user, token));
    }

    /**
     * 用户登出.
     *
     * @return 登出结果
     */
    @PostMapping("/logout")
    public Results<?> logout() {
        StpUtil.logout();
        return Results.ok("登出成功");
    }

    /**
     * 获取当前登录用户信息.
     *
     * @return 用户信息
     */
    @GetMapping("/info")
    public Results<UserInfoDTO> info() {
        Long userId = StpUtil.getLoginIdAsLong();
        UserEntity user = userService.getById(userId);
        if (user == null) {
            return Results.fail(404, "用户不存在");
        }
        return Results.ok(toUserInfo(user, null));
    }

    /**
     * 检查登录状态.
     *
     * @return 登录状态
     */
    @GetMapping("/isLogin")
    public Results<Boolean> isLogin() {
        return Results.ok(StpUtil.isLogin());
    }

    /**
     * 转换为用户信息DTO（不包含敏感字段）.
     *
     * @param user  用户实体
     * @param token Sa-Token 令牌
     * @return 用户信息DTO
     */
    private UserInfoDTO toUserInfo(UserEntity user, String token) {
        return UserInfoDTO.builder()
                .id(user.getId())
                .username(user.getUsername())
                .token(token)
                .build();
    }

}