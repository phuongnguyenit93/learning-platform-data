# Quản lý khoản mở, đối chiếu và xử lý thanh toán từng phần

Trong công nợ phải trả, hóa đơn vẫn có thể đang mở dù doanh nghiệp đã trả một phần tiền. Ngược lại, hóa đơn gốc đã clear cũng chưa chắc nghĩa vụ đã hết nếu hệ thống tạo một residual item cho phần còn lại.

Người làm SAP Functional phải đọc đồng thời **số dư ròng, các khoản mục và quan hệ clearing**. Chỉ nhìn màu trạng thái hoặc cộng các hóa đơn Có đang mở có thể dẫn đến trả trùng hoặc báo sai phần còn nợ.

Bài học hướng dẫn cách quản lý khoản mở supplier, đối chiếu với sổ cái và dữ liệu đối tác, lựa chọn partial payment/residual item/on-account, sau đó kiểm chứng bằng chứng từ và số dư. Phạm vi chính là FI-AP thông thường; ứng trước special G/L và các xử lý đặc thù cần được nhận diện riêng.

Sau khi học, bạn có thể:

- Phân biệt khoản mở, khoản đã clear, khoản quá hạn và khoản bị block thanh toán.
- Tính công nợ ròng khi có payment Nợ và credit memo cùng mở.
- Giải thích khác biệt giữa partial payment, residual item và payment on account.
- Đối chiếu công nợ tại một ngày chốt, kể cả khoản được clear sau đó.
- Chọn đúng khoản mục để thanh toán/clearing và tránh ghi tiền lần hai.
- Tìm nguyên nhân clearing sai, chọn cách reset hoặc đảo phù hợp và lưu dấu vết.

## 1. Đọc trạng thái ở đúng đối tượng

### 1.1. Open item không đồng nghĩa toàn bộ số tiền chưa từng trả

Tài khoản supplier được quản lý theo khoản mục mở. Khi phát sinh công nợ, hệ thống lưu khoản mục để theo dõi; clearing liên kết các khoản đối ứng và đánh dấu chúng đã tất toán theo quy trình. [SAP Help: Clearing Process](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/a21af993466648b994144cdd15ab1a39.html).

Một hóa đơn Có 100 triệu và một partial payment Nợ 40 triệu có thể cùng mở. Số dư ròng còn Có 60 triệu, mặc dù dòng hóa đơn vẫn mang số tiền 100 triệu. Không trả thêm 100 triệu chỉ vì hóa đơn chưa có clearing status.

### 1.2. Các khái niệm độc lập

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Open | Khoản mục đã được clear chưa? | Hóa đơn và partial payment đều còn mở |
| Cleared | Khoản mục đã được ghép/tất toán bằng clearing chưa? | Hóa đơn gốc đã clear với payment và residual |
| Due/overdue | Theo dữ liệu hạn và ngày đánh giá, đã đến/quá hạn chưa? | Hóa đơn mở nhưng chưa đến hạn |
| Payment block | Khoản mục có bị chặn khỏi xử lý thanh toán phù hợp không? | Invoice logistics đã ghi nhưng bị block |
| Payment posted | Đã có chứng từ thanh toán kế toán chưa? | Payment đã ghi nhưng chưa clear hóa đơn |
| Bank processed | Ngân hàng đã thực hiện/ghi nhận giao dịch đến đâu? | Cần bằng chứng ngân hàng riêng |

Cleared là trạng thái kế toán của khoản mục. Nó không tự thay cho xác nhận ngân hàng, cũng không chứng minh mọi khoản liên quan supplier đều hết nợ.

Một invoice đã clear với residual item có thể không còn xuất hiện trong danh sách hóa đơn mở, nhưng residual vẫn là công nợ. Một supplier có số dư bằng không có thể vẫn có hai khoản mở Nợ/Có bù nhau chưa được housekeeping clearing.

### 1.3. Luôn dùng đủ khóa chứng từ

Khi tra cứu, ghi company code, fiscal year, document number và line item của đối tượng cần xử lý. Nếu dữ liệu đến từ nhiều hệ thống, giữ thêm định danh hệ thống/client.

Mã supplier hoặc số tham chiếu hóa đơn chưa đủ để xác định một dòng duy nhất. Một supplier có thể hoạt động ở nhiều company code; cùng số tham chiếu cũng có thể cần điều tra trùng nghiệp vụ hoặc dữ liệu nguồn khác nhau.

## 2. Lập danh sách khoản mở có thể đối chiếu

### 2.1. Chốt phạm vi trước khi đọc số

```text
Hệ thống và thời điểm chạy:
Company code:
Supplier hoặc nhóm supplier:
Key date:
Loại tiền và đơn vị:
Normal items / special G/L / noted items:
Open / cleared / all items:
Ledger hoặc phạm vi dữ liệu kế toán tương thích:
Bộ lọc thanh toán, đến hạn và block:
Quy ước dấu:
```

Trong Manage Supplier Line Items, các tiêu chí như supplier, company code, open on key date và item type quyết định tập dữ liệu. Không dùng một variant cũ mà chưa kiểm tra các điều kiện đang lưu. [SAP Help: View Supplier Line Items](https://help.sap.com/docs/s4hana-cloud-best-practices/accounts-payable-j60-at/view-supplier-line-items?locale=en-US&state=PRODUCTION&version=2608).

Nếu muốn giải thích số dư toàn supplier tại ngày chốt, đừng chỉ lọc invoice hoặc một document type. Payment, credit memo, residual và các dòng giảm nợ có thể nằm ngoài lựa chọn đó.

### 2.2. Các cột cần có

| Nhóm thông tin | Trường cần đọc |
|---|---|
| Nhận diện | Supplier, company code, document/fiscal year/item, reference |
| Giá trị | Số tiền, chiều Nợ/Có, document currency, company code currency |
| Thời gian | Posting date, baseline, due date, clearing date |
| Trạng thái | Open/cleared, payment block, trạng thái ghi sổ |
| Liên kết | Invoice reference, payment/residual reference, clearing document |
| Kiểm soát | Reason code, payment method, thông tin liên quan payment run khi áp dụng |
| Sổ cái | Reconciliation account thực tế và ledger/phạm vi phù hợp |

Ứng dụng supplier balances có thể cho điểm bắt đầu theo kỳ; từ số Nợ/Có truy xuống line items để giải thích biến động. Không chỉ lấy số lũy kế mà bỏ qua các dòng tạo nên nó. [SAP Learning: Managing Supplier Invoices and Line Items](https://learning.sap.com/courses/explaining-payables-invoice-processing/managing-supplier-invoices-and-line-items_e4b65dc3-036b-45c2-b73c-ff8d728442a4).

### 2.3. Công thức công nợ ròng

Trong bài, dùng số Có công nợ là dương:

```text
Công nợ ròng = Tổng khoản mở Có − Tổng khoản mở Nợ
```

Với đối chiếu theo kỳ:

```text
Công nợ cuối = Công nợ đầu + Hóa đơn tăng nợ
              − Credit memo − Thanh toán
              ± các biến động khác thuộc cùng phạm vi
```

Nếu file G/L dùng Nợ dương/Có âm, chuẩn hóa dấu trước khi so. Không trừ sai dấu payment Nợ rồi biến một khoản trả thành tăng nợ.

Đồng thời, phân biệt số dư với tổng trị tuyệt đối. Hóa đơn Có 100 và payment Nợ 40 có tổng giá trị tuyệt đối 140 nhưng chỉ còn công nợ ròng Có 60.

## 3. Ba phương pháp khi số tiền trả nhỏ hơn hóa đơn

### 3.1. Partial payment

Partial payment ghi một khoản trả có liên kết với khoản mở gốc, trong khi hóa đơn và khoản thanh toán vẫn mở. SAP lưu tham chiếu tới chứng từ/năm/dòng hóa đơn để truy vết; khi trả phần còn lại, cần xử lý đúng cả các khoản liên quan. [SAP Help: Posting Partial Payments](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/3cead353ca9f4408e10000000a174cb4.html).

Ví dụ giả định độc lập:

```text
Invoice: Có supplier 100
Partial payment: Nợ supplier 40
Khoản mở: Có 100 và Nợ 40
Công nợ ròng: Có 60
```

Điểm cần quản lý là hóa đơn gốc vẫn hiển thị toàn số tiền ở dòng của nó. Báo cáo phải xem các payment liên quan để biết phần thực còn nợ.

### 3.2. Residual item

Với residual item, khoản gốc được clear và một khoản mở mới phản ánh phần còn lại. Hệ thống giữ liên kết tới khoản gốc; điều kiện thanh toán của residual phụ thuộc thiết lập phù hợp, không mặc định mọi hệ thống dùng một ngày hạn mới giống nhau. [SAP Help: Posting Residual Items](https://help.sap.com/docs/SAP_ERP/c587d5cadece40a285ce9a6d4a2a4908/3fead353ca9f4408e10000000a174cb4.html).

```text
Invoice gốc: Có 100 → đã clear
Thanh toán: 40
Residual mới: Có 60 → còn mở
Công nợ ròng: Có 60
```

Việc hóa đơn gốc đã clear không cho phép kết luận supplier hết nợ. Cần theo residual để quản lý tuổi nợ, thanh toán tiếp và đối chiếu.

### 3.3. Payment on account

Payment on account ghi Nợ supplier nhưng chưa clear với một khoản cụ thể. Có thể được dùng khi cần ghi nhận một khoản tiền đã chi nhưng chưa xác định được hóa đơn hoặc chưa thể ghép theo quy trình.

Sau khi xác định đúng tài liệu, dùng chức năng clearing phù hợp để ghép payment với các khoản đối ứng; không tạo thêm payment ngân hàng chỉ để gắn hóa đơn. Clear Outgoing Payments hỗ trợ tìm và clear các khoản thanh toán supplier chưa được gắn phù hợp, kể cả nhiều khoản mục. [SAP Help: Clear Outgoing Payments](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/9b618a542f2b0165e10000000a44538d.html?q=account+payable).

Đừng chỉ ghi số hóa đơn vào Text rồi coi như đã clear hoặc đã có invoice reference đúng cơ chế. Cần kiểm tra liên kết và trạng thái thực tế trên khoản mục.

### 3.4. So sánh khi invoice 100 và trả 40

| Tiêu chí | Partial payment | Residual item | On account |
|---|---|---|---|
| Hóa đơn gốc | Vẫn mở | Đã clear theo nhánh | Thường vẫn mở vì chưa ghép |
| Khoản trả | Nợ 40 mở, có liên kết phù hợp | Tham gia clearing khoản gốc | Nợ 40 mở, chưa gắn khoản cụ thể |
| Khoản còn lại | Ròng 60 từ các khoản mở | Khoản mới Có 60 | Ròng 60 nếu cùng phạm vi, cần xác định ghép |
| Truy vết | Hóa đơn gốc và các payment | Hóa đơn gốc, clearing và residual | Payment trước, sau đó xác nhận nguồn/ghép |
| Công việc tiếp | Trả/ghép đủ các khoản liên quan | Quản lý residual và điều kiện của nó | Làm rõ, sau đó clearing đúng |
| Tổng nghĩa vụ | Có 60 | Có 60 | Có 60 nếu invoice và payment thực sự thuộc nhau |

Cùng số dư ròng không có nghĩa cùng cấu trúc khoản mục hoặc cùng mức độ đã đối chiếu. On-account 40 của một giao dịch khác không được tự trừ vào invoice 100 chỉ vì cùng supplier mà chưa làm rõ mục đích.

### 3.5. Không nhầm với ứng trước hoặc trả góp theo payment term

Một khoản tiền trả trước khi có hóa đơn có thể thuộc quy trình down payment/special G/L. “Post on Account” trên một giao diện không bảo đảm luôn là khoản AP thường; cần đọc special G/L indicator và tài khoản thực tế. SAP có quy trình down payment riêng với bước yêu cầu, ghi ứng trước, invoice và clearing. [SAP Help: Down Payments](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/80371815bbfb4a69a9cc061ca6aedc33.html).

Còn installment payment term chia nghĩa vụ thành các kỳ hạn theo thiết kế. Nó khác với việc một invoice thông thường được trả thiếu rồi chọn partial/residual. Khi khoản mục có nhiều kỳ, xác định đúng kỳ được thanh toán thay vì coi mọi dòng cùng một hạn.

## 4. Điều kiện trước khi ghi hoặc clear

### 4.1. Xác nhận giao dịch tiền và chứng từ đã tồn tại

Trước khi thao tác:

1. Hóa đơn nào đã được ghi và có số FI nào?
2. Supplier/invoicing party và company code có đúng không?
3. Khoản chi đã có chứng từ payment chưa?
4. Có payment run, bank statement hoặc tác vụ khác đang xử lý cùng khoản không?
5. Payment được thực hiện theo nhánh nào: partial, residual hay on-account?
6. Có credit memo, ứng trước, discount, withholding tax hoặc phí liên quan không?
7. Số tiền nào còn phải trả và có dữ kiện chấp thuận không?
8. Những khoản nào sẽ được chọn để clear?

Nếu màn hình báo chậm hoặc phản hồi mất, tra cứu payment đã ghi trước khi bấm tạo lại. Số tiền ngân hàng lặp có thể không được ngăn chỉ bằng việc số chứng từ FI mới khác số cũ.

### 4.2. Kiểm tra cấu hình và dữ liệu cần thiết

- Supplier có reconciliation account hợp lệ tại company code.
- Kỳ và quyền ghi/clearing phù hợp.
- Payment term, baseline và discount base trên khoản mục được đọc đúng.
- Tolerance của user/supplier và reason code phù hợp phương pháp xử lý.
- Tài khoản bank clearing, discount và difference được chuẩn bị khi cần.
- Payment block hoặc trạng thái nguồn được xử lý theo quy trình.

Tolerance nhỏ có thể cho phép ghi chênh lệch vào tài khoản thích hợp; nó không có nghĩa mọi khoản trả thiếu được phép xóa. Các hoạt động cấu hình AP phân biệt employee tolerance, supplier tolerance và điều kiện residual. [SAP Help: General Payment Settings](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/6594db89b4bd4c6abef5ce3e50e7b5cb.html).

Reason code cũng có thể điều khiển việc phần chênh còn là open item hay được đưa sang G/L. Khi mục tiêu là giữ khoản còn nợ, không chọn một mã có chức năng write-off mà chưa được phép. [SAP Help: Reason Code](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/cbe9d353ca9f4408e10000000a174cb4.html).

## 5. Ca chính: nhiều lần partial payment và một credit memo

### 5.1. Dữ kiện đầy đủ

Mọi mã chứng từ sau là nhãn học tập; trong hệ thống phải lưu số FI, fiscal year và line item thực tế. Không dùng mã tài khoản của ca như mã SAP mặc định.

Phạm vi:

```text
Hệ thống test
Company code C100
Supplier S100
Reconciliation account R_AP
Tiền tệ VND; bảng tính dùng triệu VND
Số dư đầu bằng không
Không thuế, discount, withholding tax, tỷ giá, phí hoặc write-off
Không special G/L và không giao dịch khác ngoài bảng
```

Invoice dịch vụ I100 dùng tài khoản chi phí E_SERVICE. Payment dùng outgoing bank clearing B_OUT. Credit memo C1 giảm cùng khoản chi phí trong ca. Cấu hình và các đối tượng cần thiết đều hợp lệ.

| Ngày | Nhãn | Nghiệp vụ | Giá trị |
|---|---|---|---:|
| 01/09/2026 | I100 | Ghi invoice dịch vụ của S100 | Có AP 120 |
| 10/09/2026 | P1 | Partial payment tham chiếu I100 | Nợ AP 45 |
| 20/09/2026 | P2 | Partial payment thứ hai tham chiếu I100 | Nợ AP 25 |
| 25/09/2026 | C1 | Credit memo đã được ghi và xác nhận cho I100, chưa clear | Nợ AP 10 |
| 05/10/2026 | P3 | Thanh toán số còn lại và clear các khoản của I100 | Giá trị cần tính |

P1/P2 là partial payments thực sự, không phải residual. Sau khi ghi chúng, I100 vẫn mở và các payment cũng mở. C1 được giữ mở tới bước cuối. Không có tác vụ khác tự clear các khoản này.

Ngày chốt cần đối chiếu là 30/09/2026. Các ca được đọc sau 05/10 nhưng không có bút toán ghi hồi vào tháng 09 ngoài dữ kiện.

Đề bài:

1. Tính công nợ sau từng bước tới 30/09.
2. Liệt kê những khoản còn mở và tổng từng chiều tại ngày chốt.
3. Tính số phải trả ở P3.
4. Chỉ ra các khoản phải chọn khi clear bước cuối.
5. Tính số dư R_AP và tác động chi phí/bank clearing sau cùng.
6. Giải thích vì sao sau 05/10 cần key date 30/09 nếu đối chiếu tháng 09.

### 5.2. Bút toán trước ngày chốt

| Chứng từ | Nợ | Có | Giá trị |
|---|---|---|---:|
| I100 | E_SERVICE | Supplier S100 / tác động R_AP | 120 |
| P1 | Supplier S100 / tác động R_AP | B_OUT | 45 |
| P2 | Supplier S100 / tác động R_AP | B_OUT | 25 |
| C1 | Supplier S100 / tác động R_AP | E_SERVICE | 10 |

Supplier line và tác động R_AP là một khoản được nhìn ở hai cấp, không phải hai bút toán độc lập để nhập thêm.

Công nợ theo từng mốc:

```text
Sau I100: Có 120
Sau P1: Có 120 − Nợ 45 = Có 75
Sau P2: Có 120 − Nợ 45 − Nợ 25 = Có 50
Sau C1: Có 120 − Nợ 45 − Nợ 25 − Nợ 10 = Có 40
```

Tại 30/09:

| Khoản mục | Chiều | Giá trị | Trạng thái tại ngày chốt |
|---|---|---:|---|
| I100 | Có | 120 | Open |
| P1 | Nợ | 45 | Open |
| P2 | Nợ | 25 | Open |
| C1 | Nợ | 10 | Open |
| Tổng mở Có | | 120 | |
| Tổng mở Nợ | | 80 | |
| Công nợ mở ròng | Có | 40 | |

Nếu báo cáo chỉ chọn invoice, người xem có thể thấy 120 triệu. Nếu chỉ cộng các khoản mở Nợ, sẽ thấy 80 triệu. Không số nào trong hai số này thay được công nợ ròng Có 40 triệu.

### 5.3. Đối chiếu với G/L tại 30/09

R_AP của riêng S100 trong mô hình:

```text
Có phát sinh từ I100: 120
Nợ từ P1/P2/C1: 45 + 25 + 10 = 80
Số dư R_AP do nhóm chứng từ: Có 40
```

Các tài khoản G/L liên quan của ca:

| Tài khoản | Tác động ròng tại 30/09 |
|---|---:|
| E_SERVICE | Nợ 110 |
| B_OUT | Có 70 |
| R_AP | Có 40 |

Nợ 110 bằng Có 70 + Có 40. Chi phí giảm 10 do credit memo; số tiền đã đi vào chứng từ thanh toán là 70. Chưa có P3 vào tháng 09.

B_OUT còn được xử lý ở bước ngân hàng theo quy trình riêng, nằm ngoài ca này. Không gọi số dư B_OUT Có 70 là tiền ngân hàng cuối cùng đã được xác nhận chỉ dựa vào chứng từ payment.

### 5.4. Thanh toán đợt cuối ngày 05/10

Số tiền cần trả:

```text
P3 = 120 − 45 − 25 − 10 = 40 triệu VND
```

Chọn đúng tập:

```text
I100: Có 120
P1: Nợ 45
P2: Nợ 25
C1: Nợ 10
P3 mới: Nợ 40
Chênh lệch của tập = 0
```

Bút toán tiền mới của P3 trong mô hình:

```text
Nợ supplier S100 / tác động R_AP: 40
Có B_OUT: 40
```

Bước này vừa ghi thêm 40 triệu tiền thanh toán vừa clear tập khoản mục liên quan theo quy trình. Chỉ trả 40 triệu là đúng; không tạo payment mới 120 triệu rồi dùng việc invoice vẫn mở để giải thích.

Sau khi ghi/clear, đọc từng khoản I100, P1, P2, C1 và P3 cùng clearing document/date thực tế. Các nhãn học tập không yêu cầu mọi ứng dụng phải dùng một số chứng từ clearing tách biệt; hệ thống có thể thể hiện quan hệ qua chứng từ thanh toán/clearing tương ứng.

Trong các quy trình có Post Outgoing Payments, người dùng nhập dữ liệu thanh toán, chọn supplier và các open items rồi ghi; kết quả phải được mở lại để xác nhận. Tên trường cụ thể phụ thuộc phiên bản và cách triển khai. [SAP Help: Post Outgoing Payments](https://help.sap.com/docs/s4hana-cloud-best-practices/produce-and-sell-standard-products-inventory-management-54u-sg/post-outgoing-payment).

### 5.5. Nếu màn hình vẫn chênh 25 triệu

Giả sử khi chọn khoản, P2 bị ẩn bởi bộ lọc nên người dùng chỉ chọn:

```text
Có 120 − Nợ 45 − Nợ 10 − Nợ 40 = Có 25
```

Không nhập thêm 25 triệu tiền mới hoặc xóa 25 triệu vào tài khoản difference ngay. P2 đã được ghi theo dữ kiện; cần tìm đúng payment bằng số chứng từ, supplier, ngày, loại tiền và tham chiếu rồi đưa vào tập kiểm tra.

Nếu có một khoản Nợ 25 triệu của invoice khác, cũng không chọn chỉ để đưa balance về zero. Zero là điều kiện cân của tập, chưa chứng minh ghép đúng nghiệp vụ. Phải xác nhận phạm vi và chấp thuận bù trừ khi liên quan.

### 5.6. Kết quả sau ngày 05/10

```text
Tổng tiền payment: 45 + 25 + 40 = 110 triệu
Credit memo: 10 triệu
Tổng giảm nợ: 110 + 10 = 120 triệu
AP/R_AP của nhóm I100 = 0
Chi phí ròng của ca = 120 − 10 = 110 triệu
B_OUT có tổng tác động Có 110 triệu
```

Không có bút toán “ghi chi phí 40 triệu” ở P3: chi phí đã ghi khi invoice và được điều chỉnh bởi credit memo. Payment xử lý công nợ, không tự ghi lại toàn bộ chi phí.

### 5.7. Trạng thái tại key date vẫn phải tái hiện được

Sau 05/10, danh sách currently open của riêng nhóm này có thể không còn dòng nào. Nhưng tại 30/09, bốn khoản I100/P1/P2/C1 vẫn mở và ròng Có 40 triệu.

Đối chiếu tháng 09 phải dùng open at 30/09 và G/L tới cùng thời điểm, không so số zero currently open sau 05/10 với G/L tháng 09 Có 40 rồi gọi là lệch.

Nếu chỉ muốn xem phát sinh payment tháng 09, số là 70 triệu; nếu muốn xem tổng payment tới 05/10, số là 110 triệu. Hai chỉ tiêu khác nhau và đều phù hợp dữ kiện.

## 6. Nhánh độc lập: xử lý bằng residual item

### 6.1. Dữ kiện và kết quả đầu tiên

Nhánh này bắt đầu lại từ invoice I_R Có 120 triệu và chưa có P1/P2/C1. Không cộng với ca chính.

Ngày 10/09, trả 45 triệu và chọn residual item cho 75 triệu còn lại. Các điều kiện thuế, ngoại tệ và discount vẫn không có.

Kỳ vọng:

- Invoice I_R được clear.
- Phần giảm nợ thực do tiền là 45 triệu.
- Residual R1 mới Có 75 triệu vẫn mở và có liên kết tới I_R.
- Công nợ ròng S100 và R_AP của nhánh là Có 75 triệu.

Sơ đồ số tiền ở cấp logic kế toán:

```text
Invoice gốc:
    Nợ chi phí 120 / Có supplier 120

Chứng từ thanh toán/residual:
    Nợ supplier để clear khoản gốc 120
    Có B_OUT 45
    Có supplier residual mới 75
```

Cách hệ thống hiển thị dòng hoặc split theo ledger có thể chi tiết hơn sơ đồ; dùng chứng từ thực tế để đọc. Phép kiểm tra cốt lõi là công nợ gốc đã clear, residual còn 75 và chỉ có 45 tiền mới.

### 6.2. Vì sao hóa đơn gốc đã clear nhưng vẫn còn nợ?

“Đã clear I_R” nói về khoản gốc. Nghĩa vụ 75 triệu nằm ở R1. Báo cáo theo số hóa đơn gốc cần truy cả dòng residual để trả lời số còn nợ.

Nếu bỏ residual khỏi danh sách vì nó có document type hoặc ngày khác invoice gốc, báo cáo có thể tuyên bố sai rằng đã thanh toán đủ 120 triệu. Truy liên kết original/residual và cộng đúng dòng còn mở.

Khi thanh toán tiếp, xử lý residual đang mở thay vì cố trả lại invoice gốc đã clear. Nếu tiếp tục dùng residual, có thể hình thành chuỗi khoản còn lại mới; từng bước phải giữ được liên kết và số tiền.

### 6.3. Kiểm tra hạn của residual

Không tự lấy ngày tạo residual cộng 30 ngày. Cũng không tự cho rằng nó luôn giữ nguyên mọi điều kiện gốc. Phải đọc baseline, payment term và due date thực tế của khoản mới theo thiết lập tolerance/business partner liên quan.

Nếu ý định là giữ hạn gốc, đưa điều đó vào thiết kế và ca kiểm thử. Đổi phương pháp từ partial sang residual có thể thay cấu trúc báo cáo tuổi nợ; cần kiểm tra trước khi áp dụng hàng loạt.

## 7. Nhánh độc lập: payment on account chưa ghép invoice

Một supplier có invoice I_O Có 80 triệu. Do thông tin thanh toán chưa được xác định đầy đủ, một khoản tiền 30 triệu đã được ghi Nợ supplier dưới dạng on-account thông thường, chưa có liên kết đúng với invoice. Không special G/L trong nhánh này.

```text
Invoice mở Có 80
Payment on-account mở Nợ 30
Số dư ròng supplier = Có 50
```

Số 50 chỉ trở thành “còn phải trả cho I_O” sau khi bằng chứng xác nhận khoản 30 triệu thực sự dành cho invoice đó. Nếu payment thuộc nghiệp vụ khác đang tranh chấp, phải giữ khác biệt và làm rõ trước khi bù.

### 7.1. Khi xác định đúng quan hệ

Nếu chưa đến lúc trả phần còn lại, giữ danh sách open items và ghi nhận quan hệ/tham chiếu bằng khả năng được hỗ trợ. Việc ghi chú nội bộ không tự clear 80 với 30 vì tập vẫn chênh 50.

Nếu quyết định trả nốt 50 triệu:

1. Xác nhận payment 30 đã tồn tại và không bị hủy/đảo.
2. Chọn đúng invoice 80 và on-account Nợ 30.
3. Ghi thêm payment Nợ 50/Có bank clearing 50 theo quy trình.
4. Clear tập 80 Có với 30 + 50 Nợ.
5. Đọc trạng thái, clearing reference và số dư bằng không.

Nếu không có tiền mới nhưng muốn xử lý thành residual, phải dùng nhánh được thiết kế và kiểm tra khoản mới. Không tùy ý xóa 50 triệu chỉ để hoàn tất manual clearing.

### 7.2. Clearing không luôn có tiền mới

Hai khoản đã ghi Có 40 và Nợ 40 của cùng supplier, cùng phạm vi và được phép ghép có thể được clear thủ công mà không phát sinh tiền thanh toán mới.

Ví dụ invoice 40 và credit memo 40 phù hợp nhau. Manual clearing là việc ghép các khoản sẵn có; nó khác tạo payment mới. Dù có chứng từ clearing mới, không mặc định ngân hàng đã trả thêm 40 triệu.

Trước khi dùng manual clearing, xác minh các khoản đều thuộc công nợ có thể bù theo quy trình. Không ghép invoice của supplier khác hoặc công nợ khác company code chỉ vì tiền bằng nhau nếu thiết kế không cho phép.

## 8. Đối chiếu ba phía: supplier, sổ phụ và sổ cái

### 8.1. Sổ phụ với reconciliation account

Cần cùng company code, ngày chốt, loại tiền, phạm vi ledger tương thích và nhánh công nợ. Nếu R_AP tổng hợp nhiều supplier, phải lấy đủ các supplier hoặc khoanh được phần thuộc đối tượng đang kiểm tra.

Mở rộng ca chính tại 30/09: supplier S200 khác có công nợ thường Có 30 triệu, dùng cùng R_AP, không có payment. Khi đó:

```text
S100: Có 40
S200: Có 30
Tổng AP thường: Có 70
R_AP C100 trong phạm vi mô hình: Có 70
```

Không so riêng S100 Có 40 với toàn R_AP Có 70 rồi kết luận chênh 30 triệu. Sau P3 ngày 05/10, S100 bằng zero nhưng R_AP vẫn Có 30 của S200.

Đây là đối chiếu tổng hợp của nhiều đối tượng, không phải yêu cầu mỗi supplier có một G/L riêng.

### 8.2. Với bảng đối chiếu do supplier cung cấp

Tại 30/09, giả sử supplier S100 ghi nhận invoice I100 120, payment P1 45 và credit memo C1 10; họ chưa ghi nhận P2 25. Bảng của họ còn phải thu 65 triệu, trong khi SAP của bên mua còn phải trả 40 triệu.

Chuẩn hóa cùng dấu và đơn vị:

| Thành phần | SAP bên mua | Bảng supplier |
|---|---:|---:|
| Invoice I100 | +120 | +120 |
| Payment P1 | −45 | −45 |
| Payment P2 | −25 | Chưa có |
| Credit memo C1 | −10 | −10 |
| Số dư ròng | 40 | 65 |

Cầu nối:

```text
Số supplier 65 − payment P2 chưa phản ánh 25 = số SAP 40
```

Cầu nối chỉ là kết luận hợp lệ sau khi kiểm tra P2 đúng đối tác, mục đích, ngân hàng, số tiền, ngày và tình trạng thực hiện. Chứng từ payment trong SAP chưa tự chứng minh supplier đã nhận đúng tiền. Nếu tiền bị từ chối hoặc chuyển sai, nguyên nhân và cách xử lý sẽ khác.

Không ghi thêm AP 25 triệu chỉ để khớp bảng supplier khi khoản P2 đang được điều tra. Theo dõi ngoại lệ với chứng từ và chủ xử lý.

### 8.3. Xác nhận công nợ có ngày chốt rõ

SAP có chức năng Supplier Balance Confirmation với company code và reconciliation key date để xác định các khoản thuộc xác nhận; các lựa chọn về special G/L/noted item cần được kiểm tra riêng. Ngày phát hành thư không thay ngày đối chiếu số liệu. [SAP Help: Supplier Balance Confirmation](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/d1c5eab082724f439bd58d470652349c.html).

Khi chuẩn bị tài liệu đối chiếu, giữ bảng chi tiết, tham số, số tiền và cầu nối. Một lời xác nhận tổng không thay việc giải thích payment chưa ghép hoặc hóa đơn trùng. Việc phát hành/gửi tài liệu phải theo quy trình vận hành và phân quyền của tổ chức.

## 9. Xử lý các ngoại lệ thường gặp

### 9.1. Số dư bằng không nhưng còn khoản mở

Giả sử invoice Có 20 và payment on-account Nợ 20 vẫn mở. Số dư ròng zero chưa có nghĩa housekeeping đã hoàn tất.

Kiểm tra hai khoản có thực sự thuộc nhau, không bị đảo và được phép ghép. Nếu đúng, manual clearing có thể đóng các khoản mà không tạo thêm tiền. Sau đó đọc clearing date/document và bảo đảm không có payment mới ngoài dự kiến.

Nếu hai khoản thuộc nghiệp vụ khác nhau chưa được làm rõ, giữ ngoại lệ thay vì ghép máy móc để danh sách trống.

### 9.2. Hóa đơn đã clear nhưng báo cáo vẫn còn nợ

Tìm residual item hoặc khoản mới được tạo trong clearing. Kiểm tra liên kết về hóa đơn gốc, giá trị và term/baseline của khoản mới.

Nếu tài liệu nguồn I_R không còn mở nhưng R1 Có 75 vẫn mở, kết luận đúng là “đã clear khoản gốc, còn nợ 75 trên residual”, không phải “đã trả hết invoice 120 bằng 45 tiền”.

### 9.3. Phần chênh không chỉ do trả thiếu

Trước khi chọn partial/residual, tách các thành phần:

- Chiết khấu đúng điều kiện.
- Thuế khấu trừ tại nguồn theo quy trình.
- Phí ngân hàng có tài khoản và trách nhiệm chịu phí.
- Chênh lệch tỷ giá.
- Credit memo hoặc ứng trước đã có.
- Chênh lệch cần tranh chấp hoặc write-off được phê duyệt.

Không lấy gross invoice trừ số tiền ngân hàng rồi tự gọi toàn bộ là “còn nợ supplier”. Ví dụ, một invoice 100 có chiết khấu hợp lệ 2 và số tiền trả 98 có thể được clear đầy đủ; 2 đó không phải residual nếu quy trình discount đã ghi đúng.

Ngược lại, không gọi mọi khoản trả thiếu là discount chỉ vì số phần trăm trông nhỏ. Phải có term, cơ sở, ngày và quyền xử lý đúng.

### 9.4. Ngoại tệ cần ít nhất hai góc nhìn số tiền

Một khoản có thể còn mở theo transaction currency, trong khi company code currency có chênh lệch do tỷ giá ở các thời điểm. Đối chiếu các loại tiền riêng, đọc realized/unrealized difference phù hợp và các bút toán đánh giá liên quan nếu thuộc phạm vi.

Không quy đổi toàn bộ khoản còn lại bằng tỷ giá hôm nay rồi so trực tiếp với giá trị sổ mà chưa lập cầu nối. Các ca số trong bài dùng VND duy nhất để cô lập logic khoản mở; không suy công thức VND đã bao phủ mọi tình huống ngoại tệ.

### 9.5. Payment bị từ chối hoặc đang chờ ngân hàng

Tách trạng thái:

| Lớp | Bằng chứng |
|---|---|
| Kế hoạch trả | Payment proposal hoặc danh sách được duyệt |
| Kế toán | Chứng từ payment đã ghi và khoản mục supplier |
| Phương tiện/luồng thanh toán | File, batch hoặc thông điệp liên quan |
| Ngân hàng | Kết quả chấp nhận, thực hiện, từ chối hoặc sao kê |

Đừng trả lại ngay từ danh sách hóa đơn chỉ vì supplier nói chưa nhận tiền. Trước hết xác định trạng thái payment và bằng chứng ngân hàng. Nếu phải sửa/đảo, thao tác kế toán cũng không tự bảo đảm lệnh ngân hàng đã bị hủy; cần quy trình phối hợp đúng thực tế.

## 10. Sửa clearing sai: reset khác với đảo payment

### 10.1. Tiền đã chi đúng nhưng ghép sai khoản

Ca độc lập:

- Supplier S900 có invoice A Có 60 và invoice B Có 60.
- Payment P Nợ 60 đã chi đúng, mục đích để trả A.
- P lại bị clear với B.
- Số dư ròng supplier vẫn Có 60.

Không cần tạo payment thứ hai 60 triệu để clear A. Cần làm rõ liên kết và dùng chức năng reset clearing phù hợp:

1. Xác nhận P thực sự đã ghi và giao dịch tiền hợp lệ.
2. Xác định clearing đang gắn P với B.
3. Reset theo quy trình, kiểm tra các khoản được mở lại.
4. Ghép P với A theo mục đích được xác nhận.
5. Đọc kết quả: A/P được clear đúng, B còn Có 60.

Số dư tổng trước và sau có thể vẫn Có 60. Sửa này khắc phục quan hệ khoản mục, không phải tạo một khoản chi mới.

### 10.2. Khi payment hoặc bút toán clearing thực sự sai

Nếu giao dịch không xảy ra hoặc số tiền/bút toán payment sai, chỉ reset quan hệ có thể chưa đủ. Có thể cần reset và reverse theo tình huống, sau đó xử lý lại đúng.

SAP phân biệt reset cleared items với reset và reverse clearing entry; trường hợp clearing có exchange rate difference có điều kiện đảo riêng cần tuân theo chức năng/hướng dẫn áp dụng. [SAP Help: Reset Cleared Items](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/ae72996731ab44498e1ad73c31e7e9d6.html).

Không xóa hoặc sửa dữ liệu kỹ thuật để bỏ clearing reference. Giữ đầy đủ chứng từ gốc, reset, đảo và chứng từ xử lý lại.

### 10.3. Đọc trạng thái sau sửa

Sau reset, các khoản có thể mở lại theo tác động của chức năng. Kiểm tra lại:

- Các dòng nào được mở, payment còn hay đã đảo.
- Số dư supplier và R_AP có thay đổi đúng không.
- Có discount, thuế hoặc FX adjustment cần xử lý kèm không.
- Kỳ ghi nhận và ngày clearing có đúng phương án.
- Các báo cáo key date trước/sau cần giải thích thế nào.
- Giao dịch ngân hàng đã thực hiện đang được xử lý ra sao.

Reset/đảo là bước sửa có tác động đến dấu vết, không phải cách làm sạch danh sách khoản mở theo màu trạng thái.

## 11. Quy trình quản lý khoản mở có thể lặp lại

### Bước 1: Lấy danh sách đầy đủ

Chọn supplier/company code/key date và item type. Bắt đầu bằng đủ các khoản Nợ/Có có liên quan, không chỉ hóa đơn. Nếu phải giới hạn thời gian, giữ số dư đầu và các khoản mở cũ để không bỏ nghĩa vụ.

### Bước 2: Nhóm theo chuỗi nghiệp vụ

Dùng invoice reference, residual reference, clearing document và chứng từ nguồn để nhóm. Đọc cả các khoản đã clear nếu cần giải thích chuỗi.

Không dùng số tiền bằng nhau hoặc nội dung Text làm bằng chứng duy nhất. Một payment tổng có thể trả nhiều invoice, một invoice có thể có nhiều payment.

### Bước 3: Tính phần còn nợ

Với mỗi nhóm, ghi giá trị invoice, credit memo, các payment đã ghi, discount/tax/difference phù hợp và phần còn lại. Xác định rõ số tiền cần thanh toán mới.

Trước khi thực hiện, so lại với payment đang xử lý và các tài liệu ngân hàng để tránh lặp.

### Bước 4: Chọn phương pháp theo mục tiêu

- Cần giữ invoice gốc và payment mở: partial payment theo thiết kế.
- Cần chuyển phần còn nợ thành khoản mới: residual item với term và reason code được xác nhận.
- Chưa xác định invoice phù hợp: on-account theo quy trình và tiếp tục làm rõ.
- Các khoản đối ứng đã đủ: manual clearing, không tạo tiền mới.
- Khoản chênh được phép xóa: nhánh tolerance/write-off có thẩm quyền và tài khoản đúng.

Không chọn theo mục tiêu “làm invoice biến khỏi danh sách”. Chọn theo bản chất nghĩa vụ và cách tổ chức cần theo dõi nó.

### Bước 5: Mô phỏng và kiểm tra tập chọn

Khi ứng dụng có simulation, xem trước supplier, tài khoản bank clearing, các khoản mục sẽ clear, residual/difference phát sinh và số tiền mới.

Cân zero cần đi cùng kiểm tra đúng đối tượng. Nếu zero do chọn nhầm payment của nhóm khác, dừng để sửa lựa chọn.

### Bước 6: Ghi và đọc lại kết quả

Lưu số payment/clearing và kiểm tra bằng một lần đọc mới:

- Dòng AP phát sinh đúng số tiền.
- Khoản cũ open/cleared theo phương pháp.
- Residual hoặc difference đúng giá trị và tài khoản.
- R_AP và số dư supplier khớp.
- Không có payment hay invoice trùng.
- Các bước ngân hàng còn tiếp theo được theo dõi đúng trạng thái.

Không dựa riêng vào thông báo thành công hoặc việc màn hình trả về danh sách.

### Bước 7: Theo dõi ngoại lệ đến khi đủ điều kiện đóng

Những payment on-account lâu chưa ghép, residual quá hạn hoặc chênh lệch với supplier cần có chủ xử lý và dữ kiện tiếp theo.

Một bảng theo dõi gọn:

| Trường | Mục đích |
|---|---|
| Supplier/company code | Xác định đối tượng |
| Invoice/payment/residual key | Truy chứng từ |
| Ngày chốt và loại tiền | Giữ phạm vi |
| Số dư ròng và các khoản liên quan | Biết phần còn nợ |
| Loại ngoại lệ | Chưa ghép, sai clearing, thiếu đối chiếu, tranh chấp… |
| Bằng chứng còn thiếu | Biết việc phải làm |
| Chủ xử lý/hành động | Có trách nhiệm cụ thể |
| Điều kiện đóng | Chứng từ và kết quả cần đạt |

## 12. Ma trận kiểm thử

| Ca | Kết quả cần chứng minh |
|---|---|
| Partial một đợt | Invoice gốc và payment cùng mở, số dư ròng đúng |
| Partial nhiều đợt | Mọi payment được tính một lần và có liên kết phù hợp |
| Partial + credit memo | Giảm nợ đủ các thành phần, không trả phần đã giảm |
| Trả đợt cuối | Chỉ có số tiền mới còn thiếu, tập liên quan được clear đúng |
| Residual | Invoice gốc clear, khoản mới đúng số và hạn |
| On-account | Payment tồn tại, chưa ghép; sau làm rõ không chi lần hai |
| Manual clearing không tiền mới | Các khoản có sẵn được ghép, không phát sinh ngân hàng mới |
| Key date trước clearing | Tái hiện đúng khoản mở lịch sử |
| Supplier statement | Có cầu nối cho từng chênh lệch có bằng chứng |
| G/L nhiều supplier | Lấy đủ phạm vi đối chiếu tài khoản tổng hợp |
| Clearing sai | Reset/ghép lại hoặc đảo đúng tình huống |
| Ngoại tệ/discount/tax khi thuộc phạm vi | Các thành phần được tách đúng thay vì coi tất cả là trả thiếu |

Đóng ca dựa trên số dư, trạng thái và liên kết. Không yêu cầu số lượng khoản mở luôn ít nhất có thể; phương pháp partial có thể cố ý giữ nhiều khoản mở để theo dõi.

## 13. Bài tập tự thực hành

Các bài độc lập với ca I100, trừ câu nhắc trực tiếp. Đơn vị tiền là triệu VND, không thuế, discount, ngoại tệ hoặc nghiệp vụ khác.

### Bài 1: Tính khoản còn lại

Invoice Có 90, partial payment Nợ 30, partial payment Nợ 20 và credit memo Nợ 5. Các khoản đều đang mở.

Tính tổng mở Có, tổng mở Nợ, số dư ròng và số tiền mới cần trả nếu hoàn tất toàn nhóm. Có nên trả 90 vì invoice gốc vẫn mở không?

### Bài 2: Partial so với residual

Invoice 100, trả 35. Nhánh A dùng partial, nhánh B dùng residual.

Liệt kê khoản mở sau mỗi nhánh và số dư ròng. Nhánh nào giữ invoice gốc mở? Nhánh nào cần kiểm tra hạn của khoản mới?

### Bài 3: On-account

Invoice Có 70 và payment on-account Nợ 25. Bằng chứng xác nhận payment dành cho invoice này. Chưa có khoản khác.

Nếu trả nốt thì số tiền mới là bao nhiêu? Khi ghép các khoản, có cần tạo lại payment 25 không? Nếu chưa trả tiếp, hai khoản có tự clear đầy đủ không?

### Bài 4: Ngày chốt

Tại 30/11, invoice Có 60 và partial payment Nợ 20 đều mở. Ngày 05/12, trả nốt 40 và clear toàn nhóm.

Sau 05/12, currently open của nhóm bằng zero. Công nợ tại 30/11 là bao nhiêu và cần tiêu chí gì để đối chiếu G/L tháng 11?

### Bài 5: Supplier statement

SAP có invoice 120, payments 45 và 25, credit memo 10. Supplier statement đã ghi cả hai payments nhưng chưa ghi credit memo 10.

Tính số dư SAP, số dư supplier và cầu nối. Có nên ghi thêm AP 10 trong SAP ngay để hai tổng khớp không?

### Bài 6: Số dư zero chưa clear

Cùng supplier có invoice Có 18 và credit memo Nợ 18 đã được xác nhận thuộc nhau, đều mở.

Công nợ ròng là bao nhiêu? Khi manual clearing, có cần chi thêm tiền không? Bằng chứng sau xử lý gồm gì?

### Bài 7: Chọn sai payment

Invoice A Có 50, invoice B Có 50. Payment P Nợ 50 đã chi để trả A nhưng lại clear B. Không discount/FX/thuế.

Tổng công nợ hiện tại là bao nhiêu? Cách sửa nào giữ khoản tiền đã chi và sửa quan hệ? Có cần trả A thêm 50 ngay không?

### Bài 8: Ca I100 thiếu P2 trong tập chọn

Trong ca chính, tại bước P3 người dùng chọn I100 120 Có, P1 45 Nợ, C1 10 Nợ và payment mới 40 Nợ, nhưng không chọn P2 25 Nợ.

Tính chênh của tập. Nêu bước điều tra trước khi tạo thêm payment hoặc difference posting.

## 14. Đáp án tự đối chiếu

### Bài 1

```text
Tổng mở Có = 90
Tổng mở Nợ = 30 + 20 + 5 = 55
Công nợ ròng Có = 90 − 55 = 35
Tiền mới cần trả = 35
```

Invoice gốc mở không đồng nghĩa còn chưa trả 90. Phải tính các payment và credit memo liên quan; trả thêm 90 sẽ vượt phần còn nợ 55 theo dữ kiện.

### Bài 2

Partial: invoice Có 100 mở, payment Nợ 35 mở, ròng Có 65. Residual: invoice gốc được clear theo nhánh, residual Có 65 mới mở, ròng Có 65. Nhánh residual cần đọc điều kiện/ngày hạn của khoản mới; nhánh partial vẫn giữ invoice gốc.

Không cộng hai nhánh thành tổng payment 70 vì đây là hai tình huống độc lập.

### Bài 3

Số tiền mới là 70 − 25 = 45. Dùng payment 25 đã có, không tạo lại nó. Nếu chưa trả tiếp, tập Có 70/Nợ 25 vẫn chênh 45 và không thể clear đầy đủ theo nhánh không residual/write-off. Cần giữ khoản mở hoặc chọn phương án được thiết kế.

### Bài 4

Công nợ tại 30/11 là Có 40. Dùng open on key date 30/11 hoặc tập dữ liệu phản ánh đúng trạng thái lịch sử, cùng company code, loại tiền và phạm vi. Currently open sau 05/12 zero trả lời thời điểm khác.

### Bài 5

```text
SAP = 120 − 45 − 25 − 10 = 40
Supplier = 120 − 45 − 25 = 50
Supplier 50 − credit memo 10 chưa phản ánh = SAP 40
```

Cần bằng chứng credit memo đã được ghi đúng và được hai bên xác nhận. Không tự ghi tăng AP 10 để khớp khi chênh do tài liệu supplier chưa cập nhật.

### Bài 6

Công nợ ròng zero. Manual clearing các khoản đã xác nhận không cần phát sinh tiền mới. Đọc clearing document/date, trạng thái hai khoản, số dư vẫn zero và không có dòng bank/payment ngoài dự kiến.

### Bài 7

Tổng AP ròng Có 50: có hai invoice tổng 100 trừ payment 50. Nếu giao dịch tiền đúng, dùng reset clearing phù hợp để mở lại quan hệ sai rồi ghép P với A; B còn mở 50. Không trả thêm A 50 trước khi xử lý payment đã tồn tại, vì có thể chi trùng.

### Bài 8

```text
120 − 45 − 10 − 40 = 25 triệu Có chưa cân
```

Tìm P2 bằng khóa chứng từ, supplier, company code, ngày, currency, trạng thái và invoice reference. Nếu đúng payment đã ghi nhưng bị bộ lọc che, đưa nó vào tập. Không tạo thêm 25 tiền mới hoặc write-off 25 chỉ để balance zero.

## 15. Phiếu kiểm tra trước khi xác nhận đã xử lý

- Tôi có đủ invoice, credit memo, payment và residual liên quan chưa?
- Tập khoản mục có cùng supplier/company code/currency và được phép ghép không?
- Tôi đang đọc open hiện tại hay open tại đúng ngày chốt?
- Số còn nợ đã tính cả khoản mở Nợ chưa?
- Phương pháp là partial, residual, on-account hay manual clearing không tiền mới?
- Residual có term, baseline và hạn đúng thiết kế chưa?
- Discount, thuế, FX và phí đã tách khỏi phần trả thiếu chưa?
- Payment đã tồn tại hoặc đang được ngân hàng xử lý có được kiểm tra trước khi tạo lại không?
- Clearing zero có đi cùng liên kết đúng nghiệp vụ không?
- AP và G/L khớp đúng phạm vi, không cộng trùng hai góc nhìn chưa?
- Bằng chứng supplier/ngân hàng có giải thích những chênh lệch còn lại không?
- Nếu sửa clearing, tôi đã phân biệt reset quan hệ với đảo giao dịch tiền chưa?

Quản lý khoản mở tốt là biết chính xác còn nợ bao nhiêu, khoản nào tạo ra số đó và bước xử lý tiếp theo là gì. Chuỗi chứng từ cùng các tham số ngày chốt giúp người vận hành tái hiện kết quả và tránh biến một khoản đã thanh toán thành khoản chi lần hai.
