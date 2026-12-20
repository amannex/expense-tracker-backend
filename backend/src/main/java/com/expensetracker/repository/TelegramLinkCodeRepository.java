package com.expensetracker.repository;

import com.expensetracker.model.TelegramLinkCode;
import com.expensetracker.model.User;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.time.Instant;
import java.util.Optional;

@Repository
public interface TelegramLinkCodeRepository extends JpaRepository<TelegramLinkCode, Long> {
    Optional<TelegramLinkCode> findByCode(String code);
    void deleteByUser(User user);
    void deleteByExpiresAtBefore(Instant cutoff);
}
