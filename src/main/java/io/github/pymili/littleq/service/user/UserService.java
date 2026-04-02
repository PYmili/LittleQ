package io.github.pymili.littleq.service.user;

import com.baomidou.mybatisplus.extension.service.IService;
import io.github.pymili.littleq.dto.user.UserLoginDTO;
import io.github.pymili.littleq.dto.user.UserRegisterDTO;
import io.github.pymili.littleq.entity.user.UserEntity;

/**
 * 用户 Service 接口.
 * <p>
 * 继承 MyBatis-Plus 的 {@link IService}，封装用户业务逻辑.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 * @see IService
 * @see UserEntity
 */
public interface UserService extends IService<UserEntity> {

    /**
     * 用户注册.
     *
     * @param dto 注册请求
     * @return 注册成功的用户实体
     */
    UserEntity register(UserRegisterDTO dto);

    /**
     * 用户登录验证.
     *
     * @param dto 登录请求
     * @return 登录成功的用户实体
     */
    UserEntity login(UserLoginDTO dto);

    /**
     * 根据用户名查询用户.
     *
     * @param username 用户名
     * @return 用户实体
     */
    UserEntity getByUsername(String username);

}