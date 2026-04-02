package io.github.pymili.littleq.service.user.impl;

import cn.dev33.satoken.secure.SaSecureUtil;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import io.github.pymili.littleq.dto.user.UserLoginDTO;
import io.github.pymili.littleq.dto.user.UserRegisterDTO;
import io.github.pymili.littleq.entity.user.UserEntity;
import io.github.pymili.littleq.mapper.user.UserMapper;
import io.github.pymili.littleq.service.user.UserService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

/**
 * 用户 Service 实现类.
 * <p>
 * 继承 {@link ServiceImpl} 实现 {@link UserService} 接口,
 * 提供用户相关业务操作.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 * @see UserService
 * @see ServiceImpl
 */
@Service
@RequiredArgsConstructor
public class UserServiceImpl extends ServiceImpl<UserMapper, UserEntity> implements UserService {

    /**
     * 密码加密盐值.
     */
    private static final String PASSWORD_SALT = "LittleQ@2026_has_salt_value";

    /**
     * 加密密码.
     *
     * @param password 明文密码
     * @return 加密后的密码
     */
    private String encryptPassword(String password) {
        return SaSecureUtil.sha256(PASSWORD_SALT + password);
    }

    @Override
    public UserEntity register(UserRegisterDTO dto) {
        // 检查用户名是否已存在
        if (this.getByUsername(dto.getUsername()) != null) {
            throw new IllegalArgumentException("用户名已存在");
        }
        // 创建用户，密码使用 SHA256 + 盐值 加密
        UserEntity user = UserEntity.builder()
                .username(dto.getUsername())
                .password(encryptPassword(dto.getPassword()))
                .build();
        this.save(user);
        return user;
    }

    @Override
    public UserEntity login(UserLoginDTO dto) {
        // 查询用户
        UserEntity user = this.getByUsername(dto.getUsername());
        if (user == null) {
            throw new IllegalArgumentException("用户不存在");
        }
        // 验证密码
        if (!user.getPassword().equals(encryptPassword(dto.getPassword()))) {
            throw new IllegalArgumentException("密码错误");
        }
        return user;
    }

    @Override
    public UserEntity getByUsername(String username) {
        return this.lambdaQuery()
                .eq(UserEntity::getUsername, username)
                .one();
    }

}