package io.github.pymili.littleq.service.user;

import cn.dev33.satoken.secure.SaSecureUtil;
import io.github.pymili.littleq.dto.user.UserRegisterDTO;
import jakarta.annotation.Resource;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class UserServiceTest {

    @Resource
    private UserService userService;

    @Test
    void register() {
        UserRegisterDTO dto = new UserRegisterDTO();
        dto.setUsername("admin");
        dto.setPassword("admin");
        System.out.println(userService.register(dto));
    }

    @Test
    void login() {
    }

    @Test
    void hasPasswordTest() {
        System.out.println(SaSecureUtil.sha256("LittleQ@2026_has_salt_value" + "admin123"));
    }
}