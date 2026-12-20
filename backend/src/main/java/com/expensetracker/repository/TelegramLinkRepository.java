package com.expensetracker.repository;

import com.expensetracker.model.TelegramLink;
import com.expensetracker.model.User;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.Optional;

@Repository
public interface TelegramLinkRepository extends JpaRepository<TelegramLink, Long> {
    Optional<TelegramLink> findByChatId(Long chatId);
    Optional<TelegramLink> findByUser(User user);
}
