package io.github.pymili.littleq.service.session.impl;

import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import io.github.pymili.littleq.entity.session.SessionEntity;
import io.github.pymili.littleq.mapper.session.SessionMapper;
import io.github.pymili.littleq.service.session.SessionService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

/**
 * 会话 Service 实现类.
 * <p>
 * 继承 {@link ServiceImpl} 实现 {@link SessionService} 接口,
 * 提供会话相关业务操作.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 * @see SessionService
 * @see ServiceImpl
 */
@Service
@RequiredArgsConstructor
public class SessionServiceImpl extends ServiceImpl<SessionMapper, SessionEntity> implements SessionService {

}