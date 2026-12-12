/*
 * Copyright © 2017 Vincent Lachenal
 * This work is free. You can redistribute it and/or modify it under the
 * terms of the Do What The Fuck You Want To Public License, Version 2,
 * as published by Sam Hocevar. See the COPYING file for more details.
 */
package com.github.vlachenal.webservice.bench.dao;

import java.util.UUID;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;


/**
 * Database engine specificities.<br>
 * PostgreSQL and HSQLDB have a native UUID type (and arrays), whereas MySQL
 * stores identifiers as {@code CHAR(36)}.
 *
 * @author Vincent Lachenal
 */
@Component
public class SQLDialect {

  // Attributes +
  /** Does database engine have native UUID type ? */
  private final boolean nativeUuid;
  // Attributes -


  // Constructors +
  /**
   * {@link SQLDialect} constructor
   *
   * @param nativeUuid does database engine have native UUID type
   */
  public SQLDialect(@Value("${ds.customer.nativeUuid:true}") final boolean nativeUuid) {
    this.nativeUuid = nativeUuid;
  }
  // Constructors -


  // Methods +
  /**
   * Does database engine have native UUID type (and UUID arrays) ?
   *
   * @return {@code true} if it does, {@code false} otherwise
   */
  public boolean isNativeUuid() {
    return nativeUuid;
  }

  /**
   * Convert UUID to JDBC parameter value
   *
   * @param id the UUID
   *
   * @return the UUID itself when database engine supports it, its string representation otherwise
   */
  public Object uuid(final UUID id) {
    return (id == null || nativeUuid) ? id : id.toString();
  }
  // Methods -

}
