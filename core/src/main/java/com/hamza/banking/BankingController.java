package com.hamza.banking;
import org.springframework.web.bind.annotation.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import java.util.*;
@RestController @RequestMapping("/api/v1") @CrossOrigin(origins = "http://localhost:4200")
public class BankingController {
 private final JdbcTemplate db;
 public BankingController(JdbcTemplate db){this.db=db;}
 @GetMapping("/accounts/{ref}") public Map<String,Object> account(@PathVariable String ref){try{return db.queryForMap("select account_ref,balance,currency from accounts where account_ref=?",synthetic(ref,"SYN-A-"));}catch(org.springframework.dao.EmptyResultDataAccessException e){throw new ResponseStatusException(HttpStatus.NOT_FOUND,"Account not found");}}
 @GetMapping("/accounts/{ref}/transactions") public List<Map<String,Object>> statement(@PathVariable String ref){return db.queryForList("select t.transaction_ref,t.amount,t.currency,t.description,t.status,t.occurred_at from bank_transactions t join accounts a on a.id=t.account_id where a.account_ref=? order by occurred_at desc limit 100",synthetic(ref,"SYN-A-"));}
 @GetMapping("/payments/{id}") public Map<String,Object> payment(@PathVariable String id){try{return db.queryForMap("select transaction_ref,status,amount,currency from bank_transactions where transaction_ref=?",synthetic(id,"SYN-TXN-"));}catch(org.springframework.dao.EmptyResultDataAccessException e){throw new ResponseStatusException(HttpStatus.NOT_FOUND,"Payment not found");}}
 @GetMapping("/fraud/queue") public List<Map<String,Object>> fraud(){return db.queryForList("select f.id,f.severity,f.reason,f.review_status,t.transaction_ref,t.amount,t.currency,t.description,t.status as transaction_status,a.account_ref,c.card_ref,c.status as card_status from fraud_flags f join bank_transactions t on t.id=f.transaction_id join accounts a on a.id=t.account_id join bank_cards c on c.account_id=a.id where f.review_status='PENDING' order by f.flagged_at desc");}
 public record ReviewRequest(String reviewer,String decision) {}
 @PostMapping("/fraud/{id}/review") @Transactional public Map<String,Object> review(@PathVariable UUID id,@RequestBody ReviewRequest request) {
  if(request==null||request.reviewer()==null||request.reviewer().isBlank()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Reviewer is required");
  if(request.decision()==null||!Set.of("APPROVE","REJECT").contains(request.decision().toUpperCase(Locale.ROOT))) throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Decision must be APPROVE or REJECT");
  String decision=request.decision().toUpperCase(Locale.ROOT);
  Map<String,Object> flag;
  try { flag=db.queryForMap("select f.id,t.account_id from fraud_flags f join bank_transactions t on t.id=f.transaction_id where f.id=? and f.review_status='PENDING' for update",id); }
  catch(org.springframework.dao.EmptyResultDataAccessException e) { throw new ResponseStatusException(HttpStatus.NOT_FOUND,"Pending fraud flag not found"); }
  db.update("insert into fraud_reviews(id,flag_id,reviewer,decision) values (?,?,?,?)",UUID.randomUUID(),id,request.reviewer().trim(),decision);
  db.update("update fraud_flags set review_status=? where id=?",decision.equals("APPROVE")?"APPROVED":"REJECTED",id);
  if(decision.equals("APPROVE")) db.update("update bank_cards set status='BLOCKED' where account_id=?",flag.get("account_id"));
  return Map.of("flagId",id,"decision",decision,"cardAction",decision.equals("APPROVE")?"BLOCKED":"UNCHANGED","reviewer",request.reviewer().trim());
 }
 private String synthetic(String value,String prefix){if(value==null||!value.matches(java.util.regex.Pattern.quote(prefix)+"[0-9]{4}")) throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Synthetic reference required"); return value;}
}