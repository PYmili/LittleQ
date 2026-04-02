package io.github.pymili.littleq.mapper.session;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import io.github.pymili.littleq.entity.session.SessionEntity;
import org.apache.ibatis.annotations.Mapper;

/**
 * 会话 Mapper 接口.
 * <p>
 * 继承 MyBatis-Plus 的 {@link BaseMapper}，提供基础的 CRUD 操作.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 * @see BaseMapper
 * @see SessionEntity
 */
@Mapper
public interface SessionMapper extends BaseMapper<SessionEntity> {

}