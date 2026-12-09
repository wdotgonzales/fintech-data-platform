## Unit 1

### What I've finished
1. Work through the SQLBolt lessons on filtering, sorting, joins and the order of execution of a query. Skim what you already know. - Done
2. Read the PostgreSQL tutorial chapters on joins and aggregate functions. - Done
3. Complete the Simple SQL Queries and Joins and Subqueries sets on pgexercises.com. - Done
4. Solve 5 easy problems tagged joins or aggregation on DataLemur or the LeetCode SQL 50 plan. - Done

### Knowledge check

1. Write in notes/unit1.md the order SQL evaluates a query (FROM and JOIN, WHERE, GROUP BY, HAVING, SELECT, ORDER BY, LIMIT) with one example from your tables showing why you cannot use a SELECT alias in WHERE.

```sql
select 
	name as full_name 
from 
	customers
where 
	full_name ilike '%angie%'
```

We cannot use the alias `full_name` in where because SQL read `where` first after `from` and `join`, while `select` where `full_name` alias reside is read later on.

2. What is the logical order SQL evaluates the clauses of a query?
    1: FROM and JOIN, 
    2: WHERE, 
    3: GROUP BY, 
    4: HAVING, 
    5: SELECT, 
    6; ORDER BY, 
    7: LIMIT

3. What is the difference between WHERE and HAVING?
`WHERE` is used after select, mainly used to filter based on the current output of the columns, however in `HAVING` is used after `GROUP BY`, where we use this filter after we used aggregation like `SUM` after we grouped it.

4. When does a LEFT JOIN behave like an INNER JOIN because of a filter you added?
It behave if we say use: col_name is not `NULL`

5. How do you find rows in table A that have no match in table B?
`RIGHT JOIN`