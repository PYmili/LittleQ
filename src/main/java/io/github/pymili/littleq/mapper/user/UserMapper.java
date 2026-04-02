package io.github.pymili.littleq.mapper.user;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import io.github.pymili.littleq.entity.user.UserEntity;
import org.apache.ibatis.annotations.Mapper;

/**
 * 用户 Mapper 接口.
 * <p>
 * 继承 MyBatis-Plus 的 {@link BaseMapper}，提供基础的 CRUD 操作.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 * @see BaseMapper
 * @see UserEntity
 */
@Mapper
public interface UserMapper extends BaseMapper<UserEntity> {

}