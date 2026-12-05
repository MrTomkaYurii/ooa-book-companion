# UC1 Lend book
Main success scenario:
1. The librarian selects a reader and a copy.
2. The system checks that the reader has no overdue loans.
3. The librarian confirms the lending.
4. The system creates a loan in the state "issued" and sets the due date.
Extensions:
2a. The reader has an overdue loan:
  1. The system forbids the lending and shows the overdue loans of the reader.

# UC2 Renew loan
Main success scenario:
1. The reader selects an active loan.
2. The system checks the number of renewals.
3. The reader renews the loan.
4. The system moves the due date.

# UC3 Return book
Main success scenario:
1. The reader hands in a copy.
2. The librarian returns the copy by its inventory number.
3. The system moves the loan to the state "returned".
