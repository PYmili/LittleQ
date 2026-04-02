package io.github.pymili.littleq.service.ai;

import io.github.pymili.littleq.entity.message.MessageItem;
import jakarta.annotation.Resource;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.Message;
import org.springframework.boot.test.context.SpringBootTest;

import java.util.List;

@SpringBootTest
class AiSessionTest {

    @Resource
    private AiSession session;

    @Test
    public void addMessageTest() {
        session.addSession("1", 1L);
        boolean added = session.addMessage(
                "1",
                MessageItem.assistant("你好")
        );
        System.out.println(added);
    }

    @Test
    public void getMessages() {
        List<Message> messages = session.getMessages("1");
        System.out.println(messages);
    }

}