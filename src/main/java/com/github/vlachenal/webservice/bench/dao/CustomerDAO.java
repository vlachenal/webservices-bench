/*
 * Copyright © 2017 Vincent Lachenal
 * This work is free. You can redistribute it and/or modify it under the
 * terms of the Do What The Fuck You Want To Public License, Version 2,
 * as published by Sam Hocevar. See the COPYING file for more details.
 */
package com.github.vlachenal.webservice.bench.dao;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.UUID;

import javax.sql.DataSource;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.BatchPreparedStatementSetter;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

import com.github.vlachenal.sql.ClauseMaker;
import com.github.vlachenal.sql.Clauses;
import com.github.vlachenal.sql.SQL;
import com.github.vlachenal.sql.SQLQuery;
import com.github.vlachenal.webservice.bench.dto.CustomerDTO;
import com.github.vlachenal.webservice.bench.dto.PhoneDTO;
import com.github.vlachenal.webservice.bench.dto.SearchRequestDTO;


/**
 * Customer DAO
 *
 * @author Vincent Lachenal
 */
@Repository
public class CustomerDAO {

  // Attributes +
  // SQL requests +
  /** Get customer details SQL request */
  private static final String REQ_GET_CUST = "SELECT id,first_name,last_name,birth_date,email FROM Customer WHERE id = ?";

  /** Delete all customer SQL request */
  private static final String REQ_DELETE_ALL = "DELETE FROM Customer";

  /** Delete customer SQL request */
  private static final String REQ_DELETE = "DELETE FROM Customer WHERE id = ?";

  /** Insert customer in database */
  private static final String REQ_ADD_CUSTOMER = "INSERT INTO Customer "
      + "(id,first_name,last_name,birth_date,email) "
      + "VALUES (?,?,?,?,?)";

  /** Customer exists */
  private static final String REQ_CUSTOMER_EXISTS = "SELECT 1 FROM Customer WHERE id = ?";

  /** Vacuum requests */
  @Value("${ds.customer.vacuum:}")
  private String vacuumReqs;
  // SQL requests -

  /** Phone DAO */
  private final PhoneDAO phoneDAO;

  /** Address DAO */
  private final AddressDAO addressDAO;

  /** JDBC template */
  private JdbcTemplate jdbc;

  /** Database engine specificities */
  private final SQLDialect dialect;
  // Attributes -


  // Constructors +
  /**
   * {@link CustomerDAO} constructor
   *
   * @param phoneDAO the phone DAO to use
   * @param addressDAO the address DAO to use
   * @param dialect the database engine specificities
   */
  public CustomerDAO(final PhoneDAO phoneDAO, final AddressDAO addressDAO, final SQLDialect dialect) {
    this.phoneDAO = phoneDAO;
    this.addressDAO = addressDAO;
    this.dialect = dialect;
  }
  // Constructors -


  // Methods +
  /**
   * Initialize JDBC template with datasource
   *
   * @param dataSource the datasource to use
   */
  @Autowired
  public void setDataSource(@Qualifier("ds.customer") final DataSource dataSource) {
    jdbc = new JdbcTemplate(dataSource);
  }

  /**
   * Check if customer exists
   *
   * @param customerId the customer's identifier
   *
   * @return {@code true} when customer exists, {@code false} otherwise
   */
  public Boolean customerExists(final UUID customerId) {
    return jdbc.query(REQ_CUSTOMER_EXISTS, res -> {
      return res.next();
    }, dialect.uuid(customerId));
  }

  /**
   * List all customers in database
   *
   * @param request the search request
   *
   * @return the customers
   */
  public List<CustomerDTO> search(final SearchRequestDTO request) {
    ClauseMaker idsClause = Clauses::equalsAny;
    Object ids = null;
    if(request.getIds() != null) {
      if(dialect.isNativeUuid()) {
        ids = jdbc.execute((final Connection conn) -> conn.createArrayOf("uuid", request.getIds().toArray()));
      } else if(request.getIds().isEmpty()) {
        return new ArrayList<>(); // same result as '= ANY(<empty array>)'
      } else { // No array support: 'IN (?,?,...)' with bound values
        idsClause = Clauses::in;
        ids = new SQLQuery(String.join(",", Collections.nCopies(request.getIds().size(), "?")), new ArrayList<>(request.getIds()));
      }
    }
    final SQLQuery query = SQL.select().field("id").field("first_name").field("last_name")
        .from("Customer")
        .where(SQL.clauses("first_name", Clauses::like, request.getFirstName())
               .and("last_name", Clauses::like, request.getLastName())
               .and("email", Clauses::equalsTo, request.getEmail())
               .and("birth_date", Clauses::equalsTo, request.getBirthDate())
               .and("birth_date", Clauses::greaterEquals, request.getBornAfter())
               .and("birth_date", Clauses::lesserEquals, request.getBornBefore())
               .and("id", idsClause, ids))
        .build();
    return jdbc.query(query.getQuery(), (res, rowNum) -> new CustomerDTO(res.getString(1), res.getString(2), res.getString(3)), query.values());
  }

  /**
   * Get customer details
   *
   * @param customerId the customer identifier
   *
   * @return the customer details
   */
  public CustomerDTO getDetails(final UUID customerId) {
    final CustomerDTO customer = jdbc.query(REQ_GET_CUST, res -> {
      CustomerDTO cust = null;
      if(res.next()) {
        cust = new CustomerDTO();
        cust.setId(customerId.toString());
        cust.setFirstName(res.getString(2));
        cust.setLastName(res.getString(3));
        cust.setBirthDate(res.getDate(4));
        cust.setEmail(res.getString(5));
      }
      return cust;
    }, dialect.uuid(customerId));
    if(customer != null) {
      customer.setAddress(addressDAO.getAddress(customerId));
      customer.setPhones(phoneDAO.getPhones(customerId));
    }
    return customer;
  }

  /**
   * Create customer in database
   *
   * @param customer the customer to create
   *
   * @return the customer's identifier
   */
  @Transactional
  public String createCustomer(final CustomerDTO customer) {
    final UUID customerId = UUID.randomUUID();
    jdbc.update(REQ_ADD_CUSTOMER,
                dialect.uuid(customerId),
                customer.getFirstName(),
                customer.getLastName(),
                customer.getBirthDate(),
                customer.getEmail());
    if(customer.getAddress() != null) {
      jdbc.update(AddressDAO.REQ_ADD_ADDRESS, stmt -> addressDAO.setAddressValues(stmt, customerId, UUID.randomUUID(), customer.getAddress()));
    }
    if(customer.getPhones() != null && !customer.getPhones().isEmpty()) {
      final List<PhoneDTO> phones = customer.getPhones();
      jdbc.batchUpdate(PhoneDAO.REQ_ADD_PHONE, new BatchPreparedStatementSetter() {
        @Override
        public void setValues(final PreparedStatement stmt, final int i) throws SQLException {
          phoneDAO.setPhoneValues(stmt, customerId, phones.get(i));
        }
        @Override
        public int getBatchSize() {
          return phones.size();
        }
      });
    }
    return customerId.toString();
  }

  /**
   * Delete customer.<br>
   * Address and phones will be deleted throught foreign key usage (ON DELETE CASCADE).
   *
   * @param customerId the customer's identifier
   */
  public void deleteCustomer(final UUID customerId) {
    jdbc.update(REQ_DELETE, dialect.uuid(customerId));
  }

  /**
   * Delete all customers in database
   */
  public void deleteAll() {
    jdbc.update(REQ_DELETE_ALL);
    if(vacuumReqs != null && !vacuumReqs.isEmpty()) {
      // One statement at a time: a JDBC batch runs in an implicit transaction block
      // and PostgreSQL does not allow VACUUM inside a transaction block
      for(final String req : vacuumReqs.split(";")) {
        if(!req.isBlank()) {
          jdbc.execute(req.trim());
        }
      }
    }
  }
  // Methods -

}
