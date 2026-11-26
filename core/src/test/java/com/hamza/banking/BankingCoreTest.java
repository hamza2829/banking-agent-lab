package com.hamza.banking;

import static org.hamcrest.Matchers.*;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.boot.SpringApplication;
import org.mockito.MockedStatic;
import org.mockito.Mockito;

@SpringBootTest
@AutoConfigureMockMvc
class BankingCoreTest {
    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate db;

    @BeforeEach
    void resetReviewState() {
        db.update("delete from fraud_reviews");
        db.update("update fraud_flags set review_status='PENDING'");
        db.update("update bank_cards set status='ACTIVE'");
    }

    @Test void applicationEntryPointStartsSpringBoot() {
        try (MockedStatic<SpringApplication> spring = Mockito.mockStatic(SpringApplication.class)) {
            BankingApplication.main(new String[0]);
            spring.verify(() -> SpringApplication.run(BankingApplication.class, new String[0]));
        }
    }

    @Test void syntheticAccountReturnsBalance() throws Exception {
        mvc.perform(get("/api/v1/accounts/SYN-A-0001")).andExpect(status().isOk())
                .andExpect(jsonPath("$.account_ref", is("SYN-A-0001")))
                .andExpect(jsonPath("$.currency", is("EUR")));
    }

    @Test void accountReferenceWithInvalidFormatIsRejected() throws Exception {
        mvc.perform(get("/api/v1/accounts/DE89370400440532013000")).andExpect(status().isBadRequest());
    }

    @Test void missingAccountIsNotFound() throws Exception {
        mvc.perform(get("/api/v1/accounts/SYN-A-9999")).andExpect(status().isNotFound());
    }

    @Test void accountStatementReturnsOnlyThatAccountsTransactions() throws Exception {
        mvc.perform(get("/api/v1/accounts/SYN-A-0001/transactions")).andExpect(status().isOk())
                .andExpect(jsonPath("$", hasSize(25)))
                .andExpect(jsonPath("$[0].transaction_ref", startsWith("SYN-TXN-")));
    }

    @Test void transactionStatementRejectsRealAccountIdentifiers() throws Exception {
        mvc.perform(get("/api/v1/accounts/GB82WEST12345698765432/transactions")).andExpect(status().isBadRequest());
    }

    @Test void paymentLookupReturnsStatusAndReference() throws Exception {
        mvc.perform(get("/api/v1/payments/SYN-TXN-0001")).andExpect(status().isOk())
                .andExpect(jsonPath("$.transaction_ref", is("SYN-TXN-0001")))
                .andExpect(jsonPath("$.status", is("COMPLETED")));
    }

    @Test void missingPaymentIsNotFound() throws Exception {
        mvc.perform(get("/api/v1/payments/SYN-TXN-9999")).andExpect(status().isNotFound());
    }

    @Test void invalidPaymentReferenceIsRejected() throws Exception {
        mvc.perform(get("/api/v1/payments/not-a-reference")).andExpect(status().isBadRequest());
    }

    @Test void fraudQueueContainsThirtyPlantedFlags() throws Exception {
        mvc.perform(get("/api/v1/fraud/queue")).andExpect(status().isOk())
                .andExpect(jsonPath("$", hasSize(30)))
                .andExpect(jsonPath("$[0].transaction_ref", startsWith("SYN-TXN-")))
                .andExpect(jsonPath("$[0].card_ref", startsWith("SYN-CARD-")))
                .andExpect(jsonPath("$[0].review_status", is("PENDING")));
    }

    @Test void seedContainsTwoHundredAccountsAndFiveThousandTransactions() {
        assertEquals(200, db.queryForObject("select count(*) from accounts", Integer.class));
        assertEquals(5000, db.queryForObject("select count(*) from bank_transactions", Integer.class));
        assertEquals(30, db.queryForObject("select count(*) from fraud_flags", Integer.class));
    }

    @Test void allPlantedFlagsPointToSuspiciousTransactions() {
        assertEquals(30, db.queryForObject("select count(*) from fraud_flags f join bank_transactions t on t.id=f.transaction_id where t.amount=-1200 and t.description like 'Planted suspicious%'", Integer.class));
    }

    @Test void euroTransactionsUseSyntheticReferences() {
        assertEquals(5000, db.queryForObject("select count(*) from bank_transactions where currency='EUR' and transaction_ref like 'SYN-TXN-%'", Integer.class));
    }

    @Test void approvalRecordsReviewerAndBlocksAssociatedCard() throws Exception {
        String id = firstFlagId();
        mvc.perform(post("/api/v1/fraud/" + id + "/review").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reviewer\":\"Analyst One\",\"decision\":\"APPROVE\"}"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.decision", is("APPROVE")))
                .andExpect(jsonPath("$.cardAction", is("BLOCKED"))).andExpect(jsonPath("$.reviewer", is("Analyst One")));
        assertEquals("BLOCKED", db.queryForObject(
                "select c.status from bank_cards c join bank_transactions t on t.account_id=c.account_id join fraud_flags f on f.transaction_id=t.id where f.id=?",
                String.class, UUID.fromString(id)));
        assertEquals("Analyst One", db.queryForObject("select reviewer from fraud_reviews where flag_id=?",
                String.class, UUID.fromString(id)));
    }

    @Test void rejectingFlagDoesNotBlockCard() throws Exception {
        String id = firstFlagId();
        mvc.perform(post("/api/v1/fraud/" + id + "/review").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reviewer\":\"Analyst Two\",\"decision\":\"REJECT\"}"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.cardAction", is("UNCHANGED")));
        assertEquals("ACTIVE", db.queryForObject(
                "select c.status from bank_cards c join bank_transactions t on t.account_id=c.account_id join fraud_flags f on f.transaction_id=t.id where f.id=?",
                String.class, UUID.fromString(id)));
    }

    @Test void reviewerNameIsRequired() throws Exception {
        mvc.perform(post("/api/v1/fraud/" + firstFlagId() + "/review").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reviewer\":\" \",\"decision\":\"APPROVE\"}"))
                .andExpect(status().isBadRequest());
        assertEquals(0, db.queryForObject("select count(*) from fraud_reviews", Integer.class));
    }

    @Test void decisionMustBeApproveOrReject() throws Exception {
        mvc.perform(post("/api/v1/fraud/" + firstFlagId() + "/review").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reviewer\":\"Analyst\",\"decision\":\"BLOCK\"}"))
                .andExpect(status().isBadRequest());
        assertEquals(0, db.queryForObject("select count(*) from fraud_reviews", Integer.class));
    }

    @Test void reviewRequiresJsonBody() throws Exception {
        mvc.perform(post("/api/v1/fraud/" + firstFlagId() + "/review")
                        .contentType(MediaType.APPLICATION_JSON).content("{}"))
                .andExpect(status().isBadRequest());
    }

    @Test void nullReviewBodyIsRejected() throws Exception {
        mvc.perform(post("/api/v1/fraud/" + firstFlagId() + "/review")
                        .contentType(MediaType.APPLICATION_JSON).content("null"))
                .andExpect(status().isBadRequest());
    }

    @Test void reviewCannotActOnUnknownFlag() throws Exception {
        mvc.perform(post("/api/v1/fraud/" + UUID.randomUUID() + "/review").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reviewer\":\"Analyst\",\"decision\":\"APPROVE\"}"))
                .andExpect(status().isNotFound());
    }

    @Test void reviewedFlagCannotBeReviewedTwice() throws Exception {
        String id = firstFlagId();
        String body = "{\"reviewer\":\"Analyst\",\"decision\":\"REJECT\"}";
        mvc.perform(post("/api/v1/fraud/" + id + "/review").contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isOk());
        mvc.perform(post("/api/v1/fraud/" + id + "/review").contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isNotFound());
    }

    @Test void reviewIsRecordedOnlyOnce() throws Exception {
        String id = firstFlagId();
        mvc.perform(post("/api/v1/fraud/" + id + "/review").contentType(MediaType.APPLICATION_JSON)
                .content("{\"reviewer\":\"Analyst\",\"decision\":\"APPROVE\"}")).andExpect(status().isOk());
        assertEquals(1, db.queryForObject("select count(*) from fraud_reviews", Integer.class));
    }

    @Test void reviewingOneFlagKeepsOtherFlagsPending() throws Exception {
        mvc.perform(post("/api/v1/fraud/" + firstFlagId() + "/review").contentType(MediaType.APPLICATION_JSON)
                .content("{\"reviewer\":\"Analyst\",\"decision\":\"REJECT\"}")).andExpect(status().isOk());
        mvc.perform(get("/api/v1/fraud/queue")).andExpect(status().isOk()).andExpect(jsonPath("$", hasSize(29)));
    }

    @Test void approvalIsCaseInsensitiveAndReviewerIsTrimmed() throws Exception {
        mvc.perform(post("/api/v1/fraud/" + firstFlagId() + "/review").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reviewer\":\"  Analyst  \",\"decision\":\"approve\"}"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.decision", is("APPROVE")))
                .andExpect(jsonPath("$.reviewer", is("Analyst")));
    }

    private String firstFlagId() throws Exception {
        return mvc.perform(get("/api/v1/fraud/queue")).andReturn().getResponse().getContentAsString()
                .replaceFirst("(?s).*?\\\"id\\\":\\\"([^\\\"]+)\\\".*", "$1");
    }
}
