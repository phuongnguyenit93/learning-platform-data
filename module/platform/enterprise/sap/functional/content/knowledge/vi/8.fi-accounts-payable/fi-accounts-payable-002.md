# Thiết lập reconciliation account, payment term và tolerance liên quan

Ba nhóm thiết lập này trả lời ba câu hỏi khác nhau trong công nợ phải trả:

- **Reconciliation account:** khoản phải trả của supplier được phản ánh vào tài khoản G/L nào?
- **Payment term:** từ ngày cơ sở nào, hóa đơn được hưởng chiết khấu hoặc đến hạn thanh toán khi nào?
- **Tolerance:** người dùng và quy trình được chấp nhận giới hạn ghi sổ hoặc chênh lệch nào?

Chúng cùng tham gia xử lý một hóa đơn nhưng không thay thế nhau. Tăng tolerance không sửa được tài khoản tổng hợp sai. Đổi payment term không làm một hóa đơn bị payment block trở thành đủ điều kiện trả. Ghi trực tiếp vào reconciliation account cũng không thay việc chuẩn bị dữ liệu kế toán của supplier.

Bài học hướng dẫn thiết lập và kiểm chứng ba nhóm này trong FI-AP thông thường, có liên hệ với hóa đơn mua hàng và clearing. Mọi mã, giới hạn và số tiền trong ví dụ là giả định học tập, không phải giá trị SAP bắt buộc hoặc khuyến nghị áp dụng cho mọi doanh nghiệp.

Sau khi học, bạn có thể:

- Chuẩn bị tài khoản tổng hợp và dữ liệu supplier tại đúng company code.
- Xác định payment term thực tế trên hóa đơn và kiểm tra baseline date, ngày chiết khấu, ngày đến hạn.
- Phân biệt tolerance của nhân viên, supplier, G/L clearing và Logistics Invoice Verification.
- Tính giới hạn chênh lệch khi đồng thời có ngưỡng số tiền và tỷ lệ.
- Kiểm chứng bút toán, trạng thái khoản mục và số dư sau thanh toán.
- Chẩn đoán lỗi bằng đối tượng và bằng chứng thay vì tăng giới hạn để vượt thông báo.

## 1. Nối cấu hình, dữ liệu chủ và chứng từ

| Lớp | Ví dụ đối tượng | Điều phải kiểm chứng |
|---|---|---|
| Cấu hình và dữ liệu G/L | Tài khoản reconciliation, tài khoản chiết khấu/chênh lệch | Đúng loại tài khoản, company code và mục đích dùng |
| Quy tắc nghiệp vụ | Payment term, tolerance group | Ngày, tỷ lệ, số tiền, điều kiện áp dụng đúng thiết kế |
| Gán dữ liệu chủ/người dùng | Supplier/company code, user/tolerance group | Gán đúng phạm vi và đối tượng đang xử lý |
| Giao dịch nguồn | PO, hóa đơn supplier, dữ liệu giao diện | Giá trị mặc định và giá trị thực tế đi vào chứng từ |
| Chứng từ FI | Supplier line, reconciliation account, payment data | Đúng tài khoản, hạn, điều kiện và số tiền đã ghi |
| Thanh toán/clearing | Payment, discount, difference, residual/partial | Đúng cách xử lý và trạng thái còn mở |

Dữ liệu company code của supplier gồm các thiết lập kế toán như reconciliation account và payment term. Những giá trị này tham gia mặc định hóa đơn tạo từ kế toán, nhưng chứng từ thực tế vẫn phải được kiểm tra vì có thể có nguồn hoặc giá trị thay đổi phù hợp quy trình. [SAP Learning: Supplier Master Data for Payables](https://learning.sap.com/courses/explaining-payables-management-master-data/explaining-supplier-master-data-fields-relevant-for-payables-management_c9fa0ac7-354f-45f5-a3f1-3e2964393059).

Một bản thiết kế cần mô tả cả kết quả mong đợi. “S100 dùng Z210” chưa đủ; hãy ghi Z210 có ý nghĩa ngày cơ sở, chiết khấu và hạn như thế nào, được dùng ở bước nào và kiểm thử bằng ca nào.

## 2. Thiết lập reconciliation account cho supplier

### 2.1. Chuẩn bị đúng tài khoản tổng hợp

Reconciliation account là tài khoản G/L nhận cập nhật từ sổ phụ. Trong giao dịch AP thông thường, ghi vào supplier thì tài khoản G/L tổng hợp liên quan được cập nhật; không ghi trực tiếp số tiền vào tài khoản đó như G/L độc lập. Thuộc tính Reconciliation Account for Account Type trong phần company code của G/L xác định loại sổ phụ được phép. [SAP Learning: Maintaining G/L Accounts](https://learning.sap.com/courses/basics-of-customizing-for-financial-accounting-gl-ap-ar-in-sap-s-4hana/maintaining-general-ledger-g-l-accounts).

Trước khi gán cho supplier, kiểm tra:

1. Tài khoản tồn tại trong chart of accounts và có dữ liệu company code cần dùng.
2. Thuộc tính reconciliation dành cho supplier/vendor, không phải customer.
3. Trạng thái sử dụng, posting block, currency và điều kiện tài khoản phù hợp.
4. Field status và các thiết lập liên quan đáp ứng các dòng AP dự kiến.
5. Tài khoản được đưa vào cấu trúc báo cáo và phạm vi đối chiếu đúng thiết kế.

Không dùng tên tài khoản để thay kiểm tra thuộc tính. G/L tên “Phải trả supplier” nhưng không được cấu hình reconciliation không tự tạo sổ phụ khi ghi trực tiếp.

### 2.2. Gán tại dữ liệu supplier/company code

Gán tài khoản tổng hợp trong dữ liệu kế toán của supplier tại đúng company code. Business partner có dữ liệu chung hoặc dữ liệu purchasing organization chưa chứng minh đã đủ phần kế toán.

Nhiều supplier có thể cùng dùng một reconciliation account. Khi nhập hóa đơn, supplier/invoicing party là đầu mối để xác định tài khoản tổng hợp theo dữ liệu và quy tắc áp dụng. [SAP Learning: Maintaining Business Partner Master Data](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/maintaining-business-partner-master-data_b4f2836d-945e-4ee9-a1b4-312f32d42c6f).

Ví dụ:

```text
Supplier S100 / Company code C100 → R_AP_DOM
Supplier S200 / Company code C100 → R_AP_DOM
Supplier S100 / Company code C200 → R_AP_C200 theo thiết kế riêng
```

S100 có thể hợp lệ tại C100 nhưng thiếu dữ liệu tại C200. Khi thông báo chỉ ra S100/C200, không sửa tài khoản của C100 hoặc tạo supplier trùng chỉ để tiếp tục.

### 2.3. Kiểm chứng bằng chứng từ

Ghi một hóa đơn test có supplier rõ ràng, rồi đọc:

- Supplier, company code và số chứng từ FI đầy đủ.
- Tài khoản reconciliation thực tế trên chứng từ.
- Dòng đối ứng chi phí, GR/IR hoặc giá trị phù hợp loại mua.
- Số tiền, loại tiền và chiều Nợ/Có.
- Khoản mục supplier và trạng thái open.

Nếu supplier Có 100 triệu và G/L reconciliation Có 100 triệu, đó là hai góc nhìn của một khoản phải trả. Không cộng thành 200 triệu và không ghi bút toán thứ hai để “đưa công nợ lên G/L”.

Các nhánh special G/L hoặc alternative reconciliation account cần cấu hình và ca riêng. Không mặc định mọi giao dịch của supplier đều vào cùng tài khoản thường chỉ vì master hiện tại có một giá trị.

## 3. Thiết lập payment term từ ý nghĩa nghiệp vụ

### 3.1. Tách ngày cơ sở, thời hạn và số tiền chiết khấu

Payment term xác định các điều kiện tính ngày đến hạn và chiết khấu. Để kiểm tra, cần biết baseline date, số ngày hoặc điều kiện ngày cố định, tỷ lệ và cơ sở chiết khấu. Giá trị mặc định có thể đến từ các phần master khác nhau tùy nơi tạo hóa đơn. [SAP Learning: Configuring Payment Terms and Cash Discounts](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/configuring-payment-terms-and-cash-discounts).

| Thành phần | Câu hỏi cần làm rõ |
|---|---|
| Payment term key | Mã đang dùng có đúng thỏa thuận không? |
| Baseline date | Bắt đầu tính thời hạn từ ngày nào? |
| Discount period | Trong bao lâu còn được hưởng tỷ lệ nào? |
| Discount percentage | Tỷ lệ chiết khấu là bao nhiêu? |
| Net payment period | Khi nào đến hạn không chiết khấu? |
| Discount base | Tính tỷ lệ trên số tiền nào? |
| Day limit/fixed day/months | Có điều kiện theo ngày trong tháng hoặc tháng cộng thêm không? |
| Block/method nếu được thiết kế | Có mặc định điều kiện thanh toán bổ sung nào không? |

Không đọc mã “30 ngày” rồi mặc định cộng từ posting date. Nếu baseline là document date hoặc một ngày được tính lại theo quy tắc, kết quả sẽ khác.

### 3.2. Baseline date khác posting date

- Document date phản ánh ngày trên chứng từ gốc.
- Posting date quyết định kỳ ghi nhận kế toán theo điều kiện áp dụng.
- Baseline date phục vụ tính thời hạn thanh toán.

Ba ngày có thể khác nhau. Trong cấu hình payment term, có các cách mặc định baseline từ ngày chứng từ, ngày ghi sổ hoặc ngày nhập, cùng khả năng tính theo điều kiện của term. Khi hóa đơn logistics có kết quả khác kỳ vọng, cần đọc cả logic đề xuất và các thay đổi/substitution phù hợp môi trường. [SAP Support: Payment Terms in Logistics Invoice Verification](https://help.sap.com/docs/SUPPORT_CONTENT/spmm/3362168346.html?q=TI56).

Đổi baseline để sửa hạn không tự đổi kỳ kế toán. Ngược lại, đổi posting date chỉ để đạt một ngày chiết khấu mong muốn có thể làm sai kỳ; cần sửa đúng đối tượng và giữ lý do nghiệp vụ.

### 3.3. Hóa đơn FI và hóa đơn theo PO có nguồn khác nhau

Khi kiểm thử, tách ít nhất hai tuyến:

| Tuyến | Những nơi cần đối chiếu |
|---|---|
| Hóa đơn nhập từ kế toán | Supplier/company code → giá trị đề xuất → giá trị trên dòng AP |
| Hóa đơn tham chiếu PO | Dữ liệu mua hàng/PO → hóa đơn logistics → chứng từ FI |

Không giả định sửa payment term trong company code master sẽ thay mọi PO đã có hoặc mọi hóa đơn đã ghi. Đọc các giá trị thực tế đã đi vào tài liệu nguồn và dòng AP. Nếu giao diện truyền term hoặc baseline, lưu payload liên quan để xác định nguồn của sự khác biệt.

Dù cùng supplier, hai hóa đơn có thể có ngày đến hạn khác vì khác term, baseline hoặc điều kiện giao dịch. Khi điều tra, phải dùng company code + chứng từ + fiscal year + dòng, không chỉ mã supplier.

### 3.4. Day limit không phải số ngày được nợ

Day limit dùng phân biệt các phiên bản điều kiện theo ngày trong tháng. Ví dụ, một term có thể chọn nhánh cho baseline đến ngày 15 và nhánh sau ngày 15; đó không phải mặc nhiên “được nợ 15 ngày”. Cần đọc tiếp ngày cố định và số tháng cộng thêm của từng nhánh. [SAP Support: Terms of Payment Customizing](https://help.sap.com/docs/SUPPORT_CONTENT/fiaccounting/3361878662.html).

Với term kiểu này, kiểm thử ngày 15 và ngày 16 trong cùng tháng, thêm một tháng ngắn nếu quy tắc có ngày cuối tháng. Không kiểm chứng chỉ một hóa đơn đầu tháng rồi kết luận toàn bộ term đúng.

### 3.5. Ngày đến hạn không bảo đảm được chọn thanh toán ngay

Chương trình thanh toán xét nhiều điều kiện ngoài due date: thông số lần chạy, payment block, phương thức trả, dữ liệu ngân hàng, các quy tắc chọn khoản mục và điều kiện cấu hình liên quan.

Payment program dùng baseline cùng điều kiện trên khoản mục để xác định thời hạn; cấu hình có thể có grace/tolerance days hoặc yêu cầu về chiết khấu ảnh hưởng việc chọn trả. Không dùng thời điểm được đưa vào payment proposal để thay định nghĩa ngày đến hạn trên khoản mục. [SAP Help: Selecting Open Items](https://help.sap.com/docs/SAP_ERP_SPV/72b431fb78a649da9c8b46951e64fb88/afead353ca9f4408e10000000a174cb4.html?version=6.17.30).

Nếu hóa đơn “đã đến hạn nhưng chưa trả”, hãy kiểm tra log lựa chọn và block trước khi sửa payment term.

## 4. Xác định đúng loại tolerance

### 4.1. Không có một tolerance chung cho mọi bước

| Loại | Điều nó kiểm soát | Điều nó không thay thế |
|---|---|---|
| Employee tolerance | Giới hạn ghi chứng từ, khoản mục AP/AR, tỷ lệ chiết khấu và chênh lệch được phép của user | Vai trò phân quyền, master supplier và MM invoice tolerance |
| Supplier/customer tolerance | Xử lý chênh lệch clearing, các điều kiện chiết khấu/residual theo nhóm | Giới hạn số tiền user được ghi và kiểm tra giá/lượng PO |
| G/L account tolerance | Một số xử lý chênh lệch khi clearing G/L theo thiết kế | Tolerance AP của đối tác |
| Logistics Invoice Verification tolerance | Chênh lệch giá, lượng và các điều kiện kiểm tra hóa đơn logistics | Chênh lệch tiền khi thanh toán AP |
| Tolerance/grace days của payment program | Điều kiện thời điểm chọn khoản mục theo thiết kế chương trình | Khoảng số tiền tự động ghi xóa chênh lệch |

SAP phân biệt nhóm tolerance nhân viên, G/L và business partner; chúng tác động các quy trình khác nhau. [SAP Learning: Managing Payment Differences](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/managing-payment-differences).

Ví dụ, invoice theo PO bị chặn do giá vượt mức cần xem kiểm tra MM-IV và giá trị nguồn. Tăng tolerance chênh lệch thanh toán của supplier không sửa được nguyên nhân đó.

### 4.2. Employee tolerance và cách gán user

Employee tolerance có thể giới hạn amount per document, amount per open item, cash discount per line item và permitted payment differences. Amount per document là tổng một phía Nợ hoặc Có, không phải cộng cả Nợ và Có của chứng từ đã cân. User không có gán nhóm riêng có thể chịu nhóm khóa trống theo cấu hình mặc định. [SAP Learning: Managing Posting Authorizations](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/managing-posting-authorizations).

Giả sử user được phép tối đa 150 triệu/chứng từ và 120 triệu/khoản mục AP. Một hóa đơn một dòng supplier 130 triệu có thể đáp ứng giới hạn chứng từ nhưng vượt giới hạn khoản mục. Không chỉ nhìn số lớn hơn trong hai giới hạn.

Tolerance không thay thế authorization role. Một user có giới hạn số tiền cao vẫn cần quyền sử dụng app, company code và thao tác tương ứng.

### 4.3. Supplier tolerance tại đúng company code

Xác định nhóm được gán cho supplier/company code và giới hạn của nhóm đó. Nhóm tên giống nhau ở phạm vi khác không phải bằng chứng đang dùng đúng cấu hình.

Trong Public Edition, các hoạt động cấu hình liên quan gồm Define Tolerance Groups for Employees và Define Tolerances for Customers and Suppliers. Hoạt động supplier/customer có giới hạn chênh lệch cùng các điều kiện như grace days và residual item. [SAP Help: General Payment Settings](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/6594db89b4bd4c6abef5ce3e50e7b5cb.html?locale=en-US&version=LATEST).

Không hiểu ô trống hoặc giá trị 0 là “không giới hạn” nếu chưa đọc field help. Phải kiểm tra ý nghĩa của từng trường và chạy ca biên. Cũng không dùng nhóm mặc định rộng chỉ vì user/supplier chưa được gán nhóm riêng.

### 4.4. Giới hạn hiệu lực có thể nhỏ hơn số tiền nhìn thấy

Khi cùng có tolerance của user và business partner, cả hai được kiểm tra; giới hạn thấp hơn áp dụng cho clearing. Một nhóm còn có thể có cả ngưỡng số tiền lẫn tỷ lệ, nên phải tính số tiền hiệu lực từ tỷ lệ thay vì chỉ đọc ngưỡng tuyệt đối. [SAP Help: Tolerance Limits](https://help.sap.com/docs/PRODUCT_ID/3cb1182b4a184bdd93f8d62e3f1f0741/0d17fb1aeb984914a62f4fae57185f6f.html).

Trong một ca được xác nhận dùng cơ sở phần trăm B và các giới hạn đều có hiệu lực:

```text
Ngưỡng user = min(số tiền user, B × tỷ lệ user)
Ngưỡng supplier = min(số tiền supplier, B × tỷ lệ supplier)
Ngưỡng hiệu lực = min(ngưỡng user, ngưỡng supplier)
```

Công thức là cách tính cho điều kiện ca đã nêu, không thay việc đọc cơ sở tính, chiều revenue/expense, loại tiền, làm tròn và các điều kiện cash discount adjustment thực tế.

Không lấy tolerance phần trăm của một sản phẩm khác như SAP Ariba rồi áp cho FI clearing. Tên đều có chữ tolerance nhưng cách kiểm tra và đối tượng có thể khác.

## 5. Trình tự thiết lập có thể kiểm chứng

### 5.1. Chuẩn bị bản thiết kế trước thao tác

Chốt các quyết định:

- Supplier nào, company code nào và nhóm nghiệp vụ nào.
- Reconciliation account thường; nhánh special/alternative có thuộc phạm vi không.
- Payment term, nguồn baseline, cơ sở chiết khấu và các mốc thời gian.
- Tolerance group của supplier và của user thực hiện.
- Giới hạn ghi chứng từ, khoản mục và phần trăm chiết khấu.
- Cách xử lý chênh lệch ở từng chiều, tài khoản đích và reason code nếu quy trình yêu cầu.
- Các trạng thái cần kiểm tra: open, cleared, partial hoặc residual.
- Ca kiểm thử, dữ kiện và kết quả mong đợi.

Không bắt đầu bằng việc sao chép một nhóm tolerance có tên gần giống. Đọc toàn bộ giá trị của nhóm và nơi dùng hiện có; một thay đổi dùng chung có thể tác động nhiều supplier hoặc user.

### 5.2. Thực hiện theo thứ tự phụ thuộc

1. Chuẩn bị tài khoản reconciliation và tài khoản đối ứng tự động cần dùng.
2. Chuẩn bị payment term với các điều kiện đã chốt.
3. Chuẩn bị nhóm tolerance, kiểm tra loại tiền và chiều chênh lệch.
4. Gán reconciliation, payment term và tolerance cho supplier/company code.
5. Gán user với employee tolerance phù hợp; kiểm tra nhóm mặc định nếu không có gán riêng.
6. Đối chiếu payment term ở tuyến PO/MM nếu thuộc ca.
7. Xác nhận cấu hình/dữ liệu đã có ở hệ thống test.
8. Ghi hóa đơn, kiểm tra dòng AP rồi chạy các nhánh thanh toán độc lập.
9. Đọc bút toán, khoản mục, clearing và số dư G/L.
10. Ghi kết quả cùng ngoại lệ, không chỉ trạng thái lưu cấu hình.

Trong on-premise/Private Edition có công cụ tương ứng, OBB8 liên quan duy trì payment term; OBA3/OBA4 và OB57 liên quan các nhóm tolerance và gán user. Public Edition dùng các hoạt động được cung cấp trong configuration environment, không mặc định nhập transaction code cổ điển. [Terms of Payment Customizing](https://help.sap.com/docs/SUPPORT_CONTENT/fiaccounting/3361878662.html), [Dealing with Clearing Tolerances](https://help.sap.com/docs/SUPPORT_CONTENT/fiaccounting/3361878855.html).

Đối với tài khoản tự động nhận chiết khấu hoặc chênh lệch, cần cả xác định tài khoản và dữ liệu G/L hợp lệ. Tolerance cho phép một khoản chênh lệch không tự tạo tài khoản đích còn thiếu.

### 5.3. Phân biệt cấu hình với dữ liệu đã ghi

Sau khi sửa master/payment term, kiểm tra riêng:

- Hóa đơn mới có lấy đúng mặc định không.
- Hóa đơn đã ghi đang giữ baseline, số ngày, tỷ lệ và tài khoản nào.
- Việc sửa các trường trên khoản mục đã ghi có được ứng dụng/quy trình cho phép không.
- Nếu phải đảo/ghi lại, các bước sau như thanh toán/clearing đã tồn tại chưa.

Không tuyên bố lịch sử đã được cập nhật chỉ vì master hiện tại đúng. Bằng chứng cuối cùng nằm trên các chứng từ và kết quả xử lý cần xác nhận.

## 6. Ca thực hành A: tài khoản tổng hợp, hạn và chiết khấu

### 6.1. Dữ kiện chung

Toàn bộ mã dưới đây là giả định. Ca dùng company code C100, company code currency VND, không ngoại tệ, thuế, withholding tax, phí ngân hàng, chênh lệch hoặc nghiệp vụ khác. Đầu ca bằng không; kỳ, quyền và dữ liệu tài khoản/chi phí đều hợp lệ.

| Thành phần | Giá trị trong ca |
|---|---|
| Supplier | S100, có dữ liệu kế toán C100 |
| Reconciliation account thường | R_AP, đúng loại supplier tại C100 |
| Tài khoản chi phí | E_SERVICE |
| Tài khoản chiết khấu được hưởng | D_DISC |
| Tài khoản outgoing bank clearing | B_OUT |
| Payment term FI của S100/C100 | Z210 |
| Z210 | 2% nếu thanh toán trong 10 ngày từ baseline; net 30 ngày |
| Nguồn baseline | Document date; không thêm fixed day hoặc tháng |
| Document date | 01/09/2026 |
| Posting date | 03/09/2026 |
| Số tiền hóa đơn I_A | 100.000.000 VND |
| Cơ sở chiết khấu | Toàn bộ 100.000.000 VND |
| Phương pháp ghi | Gross procedure trong ca |
| Điều kiện khác | Không fixed discount override, không grace day, không payment block |

User U_AP được gán nhóm E_AP tại C100:

| Giới hạn user trong ca | Giá trị |
|---|---:|
| Amount per document | 150.000.000 VND |
| Amount per AP open item | 120.000.000 VND |
| Cash discount per line item | 3% |
| Chênh lệch tự động, ngưỡng tuyệt đối ở chiều cần dùng | 20.000 VND |
| Chênh lệch tự động, ngưỡng tỷ lệ ở chiều cần dùng | 0,10% |

Supplier S100/C100 được gán nhóm T_AP, với ngưỡng chênh lệch tuyệt đối 50.000 VND và tỷ lệ 0,20% ở chiều kiểm thử. Các giá trị này dành cho chênh lệch clearing, không thay chiết khấu hợp đồng 2%.

Đề bài:

1. Xác định tài khoản công nợ thực tế của I_A.
2. Tính hạn chiết khấu, ngày net due và số tiền chiết khấu.
3. Xác định điều kiện user khi ghi I_A.
4. So hai nhánh độc lập: trả đúng 98 triệu ngày 09/09 hoặc trả 98 triệu ngày 12/09.
5. Nếu hóa đơn được tăng lên 130 triệu với một dòng supplier, giới hạn nào của U_AP cần được kiểm tra?

Hai nhánh thanh toán là hai cách kiểm thử **độc lập** từ cùng trạng thái hóa đơn chưa thanh toán. Không trả cả hai lần vào một hóa đơn thật.

### 6.2. Kết quả về tài khoản và giới hạn nhập

Khi nhập hóa đơn đúng AP:

| Nợ | Có | Giá trị |
|---|---|---:|
| E_SERVICE | Supplier S100, được phản ánh vào R_AP | 100.000.000 VND |

S100 và R_AP cùng có tác động Có 100 triệu. Không nhập thêm một dòng Có R_AP ngoài dòng supplier.

Giới hạn user:

- Chứng từ có tổng một phía 100 triệu, nhỏ hơn 150 triệu.
- Dòng AP 100 triệu, nhỏ hơn 120 triệu.
- Tỷ lệ chiết khấu 2%, trong giới hạn 3% của ca.

Không cộng Nợ 100 và Có 100 thành “chứng từ 200 triệu” để so giới hạn 150 triệu.

Nếu I_A là 130 triệu một dòng supplier, giới hạn chứng từ 150 triệu chưa bị vượt nhưng giới hạn AP open item 120 triệu bị vượt. Chứng từ chưa đáp ứng bộ giới hạn đã chốt cho U_AP. Không chia giả tạo hóa đơn để tránh giới hạn; cần người được giao thẩm quyền và quy trình phù hợp.

### 6.3. Kết quả về ngày và số tiền

Với quy tắc ngày đơn giản của Z210:

```text
Baseline = 01/09/2026
Hạn chiết khấu = baseline + 10 ngày = 11/09/2026
Net due date = baseline + 30 ngày = 01/10/2026
Chiết khấu = 100.000.000 × 2% = 2.000.000 VND
Số trả trong thời hạn = 100.000.000 − 2.000.000
                     = 98.000.000 VND
```

Posting date 03/09 không thay baseline 01/09 trong ca. Nếu baseline thực tế trên khoản mục lại là 03/09, các mốc đơn giản tương ứng sẽ chuyển thành 13/09 và 03/10. Khi đó, kiểm tra nguồn baseline và dữ liệu chứng từ trước khi kết luận hệ thống đếm ngày sai.

Cơ sở chiết khấu không phải lúc nào cũng bằng gross amount của hóa đơn. Khi có thuế hoặc dòng không hưởng chiết khấu, phải kiểm tra discount base thực tế và thiết kế áp dụng. Trong ca này, đề đã cố định cơ sở là 100 triệu nên phép tính không có phần điều chỉnh thuế.

### 6.4. Nhánh A1: thanh toán ngày 09/09

Ngày 09/09 nằm trong thời hạn chiết khấu của ca. Với tài khoản xác định tự động hợp lệ và các điều kiện đã nêu, kết quả mong đợi:

| Nợ | Có | Giá trị |
|---|---|---:|
| Supplier S100 / tác động R_AP | B_OUT | 98.000.000 VND |
| Supplier S100 / tác động R_AP | D_DISC | 2.000.000 VND |

Bảng mô tả Nợ supplier tổng 100 triệu được đối ứng Có bank clearing 98 triệu và Có chiết khấu 2 triệu. Không hiểu thành hai lần Nợ supplier 100 triệu.

Sau clearing hợp lệ của nhánh:

```text
Hóa đơn AP Có 100.000.000
Thanh toán/clearing AP Nợ 100.000.000
AP ròng = 0
R_AP ròng do ca = 0
Tiền qua B_OUT = Có 98.000.000
Chiết khấu được hưởng = Có 2.000.000
```

Đây là chiết khấu 2 triệu theo điều kiện thanh toán, không phải 2 triệu chênh lệch nhỏ được xóa bằng tolerance. Việc 2 triệu lớn hơn ngưỡng payment difference 20.000 VND của user không tự làm chiết khấu hợp lệ thất bại.

Trong gross procedure của ca, phải chuẩn bị tài khoản nhận chiết khấu tự động. Tài liệu SAP Learning mô tả việc ghi chiết khấu vào tài khoản được cấu hình khi clearing. [Configuring Payment Terms and Cash Discounts](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/configuring-payment-terms-and-cash-discounts).

Có cơ chế điều chỉnh chênh lệch bằng cash discount adjustment trong các điều kiện riêng. Điều đó không thay kiểm tra khoản 2 triệu của A1 thực sự là chiết khấu đúng hạn.

### 6.5. Nhánh A2: trả 98 triệu ngày 12/09

Trong dữ kiện không grace day và không override, ngày 12/09 đã qua hạn chiết khấu 11/09. Khoản chênh giữa số nợ 100 triệu và số tiền 98 triệu không còn được tự giải thích bằng chiết khấu đúng hạn của Z210.

```text
Khoản phải xử lý = 100.000.000 − 98.000.000 = 2.000.000 VND
```

Khoản này vượt xa tolerance chênh lệch của ca; không mong hệ thống tự clear toàn bộ theo nhánh xóa chênh lệch nhỏ. Tùy nghiệp vụ được duyệt, có thể cần trả đủ, xử lý tranh chấp hoặc ghi partial/residual theo quy trình phù hợp.

Không sửa baseline lùi/tiến giả tạo để giữ chiết khấu. Nếu thực tế thỏa thuận cho phép gia hạn, phải có dữ kiện và cách xử lý được chấp thuận rồi kiểm thử theo điều kiện mới.

Đọc kết quả thực tế: hệ thống có thể cho ghi một partial payment mà hóa đơn vẫn mở. “Payment đã ghi” vì vậy không đồng nghĩa “hóa đơn đã clear đủ”.

## 7. Ca thực hành B: tính tolerance chênh lệch thanh toán

### 7.1. Dữ kiện riêng

Ca B độc lập với A. Mỗi nhánh bắt đầu từ một hóa đơn mới I_B chưa thanh toán, không cộng vào số của A.

| Thành phần | Dữ kiện |
|---|---|
| Company code/supplier/user | C100 / S100 / U_AP |
| Hóa đơn I_B | 10.000.000 VND |
| Payment term | ZN30, net 30, không chiết khấu |
| Ngày thanh toán | Đúng ngày cần xử lý theo ca; không vấn đề quá hạn |
| Cơ sở tính tỷ lệ tolerance được xác nhận | 10.000.000 VND |
| Supplier T_AP | 50.000 VND và 0,20% |
| User E_AP | 20.000 VND và 0,10% |
| Chiều chênh lệch cần dùng | Đã cấu hình và kiểm thử cho nhánh trả thiếu trong ca |
| Tài khoản chênh lệch | D_DIFF, tài khoản hợp lệ theo thiết kế |
| Điều kiện xử lý | Có chấp thuận nghiệp vụ cho xóa phần nhỏ trong giới hạn; không có cash discount adjustment trong ca |

Cấu hình đúng chiều chênh lệch phải được đọc trong hệ thống. Không dịch máy nhãn revenue/expense của một ví dụ AR sang AP rồi mặc định nhánh tài khoản sẽ giống nhau.

### 7.2. Tính ngưỡng hiệu lực

Supplier:

```text
10.000.000 × 0,20% = 20.000
Ngưỡng supplier = min(50.000, 20.000) = 20.000 VND
```

User:

```text
10.000.000 × 0,10% = 10.000
Ngưỡng user = min(20.000, 10.000) = 10.000 VND
```

Kết hợp:

```text
Ngưỡng hiệu lực = min(20.000, 10.000) = 10.000 VND
```

Người chỉ đọc hai ngưỡng tuyệt đối 50.000 và 20.000 sẽ dự đoán sai rằng được xóa đến 20.000 VND. Với cơ sở 10 triệu đã chốt, ngưỡng tỷ lệ của user mới là điều kiện chặt nhất.

### 7.3. Nhánh B1: trả 9.992.000 VND

```text
Chênh lệch = 10.000.000 − 9.992.000 = 8.000 VND
8.000 ≤ 10.000
```

Nhánh đạt điều kiện số tiền tolerance. Vì đề đã xác nhận chấp thuận nghiệp vụ, tài khoản và xử lý tự động phù hợp, kỳ vọng xóa 8.000 VND qua tài khoản chênh lệch, clear hóa đơn đầy đủ.

| Nợ | Có | Giá trị |
|---|---|---:|
| Supplier S100 / tác động R_AP | B_OUT | 9.992.000 VND |
| Supplier S100 / tác động R_AP | D_DIFF | 8.000 VND |

Tổng Nợ supplier là 10 triệu. Với nhánh trả thiếu được chấp nhận trong mô hình, D_DIFF mang Có 8.000 VND. Nếu thiết kế tài khoản, thuế hoặc lý do khác trong hệ thống thật, phải đọc bút toán thực tế và kỳ vọng riêng thay vì sao chép máy móc.

Kết quả cần có AP/R_AP do ca bằng không, hóa đơn đã clear và tài khoản chênh lệch đúng 8.000 VND. Một số tiền nằm trong tolerance chưa đủ nếu thiếu xác định tài khoản hoặc gặp điều kiện xử lý khác.

### 7.4. Nhánh B2: trả 9.985.000 VND

```text
Chênh lệch = 10.000.000 − 9.985.000 = 15.000 VND
15.000 > 10.000
```

Không mong tự xóa chênh lệch theo nhánh tolerance của ca. Không tăng tỷ lệ toàn nhóm chỉ để xử lý một hóa đơn đang tranh chấp.

Nếu chọn partial payment theo quy trình:

```text
Hóa đơn Có 10.000.000 vẫn mở
Payment Nợ 9.985.000 mở
Số dư ròng supplier/R_AP = Có 15.000
```

Nếu chọn residual item, quy trình có thể clear hóa đơn cũ và tạo khoản mục còn lại 15.000; cấu trúc open item khác partial payment. Payment term của khoản còn lại cần kiểm tra theo thiết lập thực tế, không tự giả định giữ mọi điều kiện của hóa đơn cũ.

### 7.5. Kiểm tra biên thay vì chỉ thử một số

Với ngưỡng 10.000 VND của ca và điều kiện còn lại không đổi:

| Chênh lệch | Kỳ vọng của nhánh tự xử lý đã thiết kế |
|---:|---|
| 9.999 VND | Trong giới hạn |
| 10.000 VND | Đạt ngưỡng, trong giới hạn theo thiết kế ca |
| 10.001 VND | Vượt giới hạn |

Chạy cả ca biên và đọc kết quả tài khoản, trạng thái; không chỉ xem thông báo “đã ghi”. Nếu tiền tệ có số lẻ hoặc có quy tắc làm tròn, bổ sung chúng vào dữ kiện kiểm thử.

## 8. Hóa đơn theo PO: không nhầm tolerance MM với FI clearing

Một hóa đơn logistics có thể được kiểm tra chênh lệch giá, lượng hoặc điều kiện liên quan so với dữ liệu mua hàng/nhập kho. Các tolerance này có thể dẫn đến payment block theo quy trình. Đây là lớp kiểm tra khác với số tiền chênh khi thanh toán một khoản AP đã ghi. [SAP Help: Setting Tolerances for Invoice Verification](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/8770b6531de6b64ce10000000a174cb4.html).

Ví dụ độc lập:

```text
PO: 100 chiếc × 100.000 VND = 10.000.000 VND
Invoice: 100 chiếc × 105.000 VND = 10.500.000 VND
Chênh giá: 500.000 VND
```

Để đánh giá invoice, cần biết tolerance giá MM-IV, trạng thái nhập kho và các dữ kiện kiểm tra áp dụng. Không so ngay 500.000 VND với ngưỡng payment difference 10.000 của ca B. Hai số có cơ sở và bước xử lý khác nhau.

Ở nhánh invoice có variance được SAP mô tả, chứng từ có thể đã được ghi nhưng bị block thanh toán khi vượt giới hạn tương ứng. Do đó, thông báo về variance không luôn có nghĩa chưa có AP; đọc trạng thái chứng từ và block trước khi nhập lại. [SAP Help: Entering Invoices with Variances](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/4570b6531de6b64ce10000000a174cb4.html).

Khi invoice đã Có AP 10,5 triệu nhưng bị block do chênh giá:

- Kiểm tra chênh lệch có do nhập sai, giá PO sai hay nghiệp vụ được duyệt.
- Xử lý theo quy trình hóa đơn/mua hàng và phê duyệt phù hợp.
- Không mở tolerance FI để cố đưa invoice vào payment run.
- Không bỏ block mà chưa làm rõ nguyên nhân.
- Không nhập thêm một invoice giống hệt vì tưởng lần đầu chưa ghi.

Nếu có withholding tax hoặc phí ngân hàng, số tiền trả khác gross invoice cũng chưa tự là “payment difference nhỏ”. Cần đọc các dòng thuế, phí và quy tắc nghiệp vụ; không dùng tolerance để gom các thành phần có bản chất khác nhau.

## 9. Ma trận chẩn đoán và kiểm thử

### 9.1. Tìm đúng đối tượng gây lỗi

| Hiện tượng | Kiểm tra ưu tiên | Tránh sửa sai đối tượng |
|---|---|---|
| Hóa đơn không xác định được tài khoản AP | Supplier/company code, reconciliation gán và G/L hợp lệ | Không ghi thẳng vào reconciliation |
| G/L tổng hợp sai nhưng supplier đúng | Tài khoản thực tế trên chứng từ, alternative/special, master tại thời điểm liên quan | Không chỉ đổi payment term |
| Net due date sai | Term và baseline thực tế, ngày/fixed day/months, nguồn FI/PO | Không đổi posting date tùy tiện |
| Không có chiết khấu mong đợi | Hạn, cơ sở, tỷ lệ, ngày xử lý và điều kiện override/grace | Không gọi ngay là tolerance quá thấp |
| User không ghi được số tiền lớn | Nhóm user, document limit, AP item limit và quyền | Không tăng supplier tolerance trước khi đọc thông báo |
| Chênh lệch nhỏ không tự clear | Ngưỡng số tiền/tỷ lệ của user và supplier, chiều, currency, tài khoản đích | Không chỉ nhìn ngưỡng tuyệt đối |
| Chênh lệch được điều chỉnh vào discount | Cơ chế cash discount adjustment và điều kiện áp dụng | Không mặc định phải vào tài khoản difference riêng |
| Payment đã ghi nhưng invoice còn mở | Partial/residual/on-account, liên kết và clearing status | Không trả lại toàn bộ lần nữa |
| Invoice theo PO bị block | Price/quantity tolerance, log và chứng từ mua hàng | Không dùng FI tolerance để bỏ kiểm tra MM |
| Master mới đúng nhưng hóa đơn cũ vẫn khác | Dữ liệu đã ghi và lịch sử thay đổi | Không giả định master tự viết lại chứng từ cũ |

SAP cho phép xử lý chênh lệch theo các nhánh như cash discount adjustment hoặc tài khoản riêng khi đáp ứng điều kiện; cả tolerance user và business partner đều có vai trò. [SAP Help: Difference Within Tolerance Limits](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/651d8af3ea974ad1a4d74449122c620e/c5e9d353ca9f4408e10000000a174cb4.html).

Với reason code, cần kiểm tra nó chỉ mô tả lý do hay còn điều khiển cách ghi khoản còn lại. Trong xử lý residual, reason code có thể dẫn phần còn lại vào G/L hoặc thành open item của đối tác theo cấu hình. [SAP Help: Reason Code](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/cbe9d353ca9f4408e10000000a174cb4.html).

### 9.2. Bộ ca kiểm thử tối thiểu

| Ca | Dữ kiện cần giữ | Kết quả cần đọc |
|---|---|---|
| Reconciliation cơ bản | Supplier/company code đúng | AP và tài khoản G/L thực tế đúng, không ghi kép |
| Supplier thiếu company code | Thiếu dữ liệu có chủ đích trong test | Bị chặn đúng điều kiện; không tạo bút toán ngoài dự kiến |
| Term từ FI | Term master và ngày cơ sở đã chốt | Giá trị đề xuất và khoản mục FI đúng |
| Term từ PO | PO có term riêng | Truy được nguồn term và kết quả FI |
| Biên ngày chiết khấu | Ngày trước, đúng hạn và sau hạn | Số chiết khấu và số tiền cần trả phù hợp từng nhánh |
| Document limit | Một ca trong và một ca vượt giới hạn | Hành vi đúng theo user và một phía số tiền |
| AP item limit | Document total còn trong nhưng một item vượt | Không bỏ sót kiểm tra khoản mục |
| Difference tolerance | Dưới, bằng và trên ngưỡng hiệu lực | Chênh lệch vào đúng tài khoản hoặc còn mở đúng cách |
| User khác nhóm | Cùng invoice, cùng supplier, khác user group | Khác biệt có thể giải thích bằng giới hạn hiệu lực |
| Partial/residual | Chọn rõ một phương pháp | Số dư và cấu trúc open item đúng |
| MM variance | Invoice theo PO có lệch được thiết kế | Log/block/giá trị AP đúng theo kiểm tra logistics |
| Thay master | So hóa đơn mới và khoản mục đã ghi | Không nhầm giá trị hiện tại với lịch sử |

Ca âm thực hiện trong test với dữ liệu có kiểm soát. Không nới toàn bộ cấu hình production để tạo một ca “vượt ngưỡng”.

Khi dùng hai user hoặc hai nhóm để đối chứng, giữ nguyên invoice, supplier, company code, loại tiền và cách clearing. Nếu thay nhiều điều kiện cùng lúc, sẽ khó biết giới hạn nào thực sự làm kết quả khác.

### 9.3. Điều kiện chấp nhận

Một nhánh đạt khi có đủ:

- Giá trị cấu hình và gán đúng tại hệ thống kiểm thử.
- Chứng từ chứa đúng supplier, reconciliation, term và baseline.
- Mốc ngày và số tiền được tính lại độc lập khớp hệ thống.
- Discount/difference dùng đúng bản chất và tài khoản.
- Trạng thái open/cleared phù hợp phương pháp đã chọn.
- AP và G/L đối chiếu đúng phạm vi, không cộng trùng.
- Không có chứng từ trùng khi chạy lại.
- Ca ngoài giới hạn có kết quả chặn hoặc xử lý còn mở theo kỳ vọng.

Một payment proposal thành công chưa thay bằng chứng payment đã ghi. Payment đã ghi cũng chưa thay bằng chứng invoice đã clear. Bước ngân hàng/clearing tài khoản ngân hàng có thể còn nằm sau đó theo quy trình đang dùng.

## 10. Mẫu hồ sơ thiết lập và lỗi

### 10.1. Phiếu thiết lập

```text
Môi trường / release:
Company code và local currency:
Supplier / invoicing party:
Reconciliation account thường và nhánh thay thế:
Payment term key và nơi mặc định:
Baseline rule:
Discount days / rates / base:
Net due rule:
User và employee tolerance group:
Document limit / AP item limit / cash discount limit:
Supplier tolerance group:
Payment difference amount / percent / direction:
Cash discount adjustment:
Difference account / reason code:
Nguồn PO/MM và invoice tolerance liên quan:
Ca kiểm thử và điều kiện đóng:
```

### 10.2. Khi có lỗi

Bổ sung số chứng từ/fiscal year/dòng, thông báo đầy đủ, số tiền gốc, số thanh toán, khoản chiết khấu kỳ vọng, chênh còn lại và trạng thái actual.

Một giả thuyết rõ:

> I_B trị giá 10 triệu không tự xóa chênh lệch 15.000 VND vì tỷ lệ 0,10% của E_AP cho ngưỡng 10.000, thấp hơn hai ngưỡng tuyệt đối đang nhìn. Cần đối chiếu nhóm gán của U_AP và cơ sở tính phần trăm trên ca; không có bằng chứng cần tăng tolerance.

Một giả thuyết khác:

> I_A được đề xuất baseline 03/09 thay vì 01/09. Cần kiểm tra rule của Z210 và dữ liệu nguồn đã vào khoản mục; giới hạn thanh toán không giải thích sự khác biệt ngày này.

Tách quan sát khỏi suy đoán. “Master hiển thị Z210” là quan sát; “invoice cũ chắc chắn dùng Z210” cần đọc chứng từ để xác nhận.

## 11. Bài tập tự thực hành

Các bài độc lập với ca A/B, trừ câu nhắc trực tiếp. Mọi số liệu là giả định; không thuế, ngoại tệ, phí hoặc nghiệp vụ khác nếu không được nêu.

### Bài 1: Đường ghi nhận reconciliation

Supplier S700 có reconciliation R700 tại C700. Người dùng nhập Nợ chi phí 40 triệu/Có supplier S700 40 triệu, sau đó định nhập thêm Có R700 40 triệu để “cập nhật G/L”.

Giải thích sai ở đâu và nêu số công nợ đúng của ca.

### Bài 2: Ngày và chiết khấu

Term T1 có 1,5% trong 10 ngày, net 30 ngày từ baseline. Baseline đã xác nhận là 01/11/2026; posting date 04/11. Discount base 80 triệu.

Tính hạn chiết khấu, ngày net due, chiết khấu và số tiền trả đúng hạn. Nếu người học cộng từ posting date, các mốc sẽ lệch thế nào?

### Bài 3: Giới hạn user

User có giới hạn 200 triệu/chứng từ và 90 triệu/AP item. Chứng từ có hai dòng chi phí Nợ 60 và 50 triệu, một dòng supplier Có 110 triệu.

Giới hạn nào bị vượt? Có nên cộng cả Nợ và Có thành 220 triệu để đánh giá document limit không?

### Bài 4: Tolerance hiệu lực

Một ca clearing không chiết khấu có cơ sở phần trăm 20 triệu. Supplier: ngưỡng tuyệt đối 60.000 VND và 0,20%. User: 30.000 VND và 0,10%. Cả hai điều kiện số tiền/tỷ lệ đều áp dụng đúng chiều, không có điều chỉnh chiết khấu.

Tính ngưỡng supplier, user và hiệu lực. Chênh lệch 18.000 và 25.000 VND nằm trong hay ngoài?

### Bài 5: Term và MM

Supplier/company code đang có term T30, nhưng PO đã có term T45. Một invoice tham chiếu PO mang T45 xuống khoản mục FI. Người dùng sửa company code master thành T20 rồi đòi tất cả invoice cũ phải thành T20.

Nêu các nơi cần kiểm tra trước khi kết luận sai cấu hình.

### Bài 6: Partial payment

Invoice AP Có 15 triệu, payment Nợ 14,7 triệu được ghi theo partial payment và chưa clear. Không có khoản khác.

Tính số dư ròng supplier/reconciliation. Hóa đơn còn mở có chứng minh payment không được ghi không? Nếu báo cáo chỉ cộng hóa đơn Có, nó sẽ đưa số nào?

### Bài 7: Tolerance không phải chiết khấu hợp đồng

Trong ca A, payment difference limit hiệu lực cho cơ sở 100 triệu là 20.000 VND. Z210 vẫn cho chiết khấu 2 triệu khi trả trong hạn và user có tỷ lệ chiết khấu cho phép 3%.

Có thể chỉ dựa vào “2 triệu > 20.000” để kết luận chiết khấu không hợp lệ không? Cần kiểm tra những gì?

### Bài 8: Chênh lệch logistics và thanh toán

Invoice theo PO cao hơn giá được đề xuất 300.000 VND. Hóa đơn đã được ghi và bị payment block theo log MM-IV. User đề nghị tăng tolerance chênh lệch clearing của supplier lên 300.000.

Đề nghị này có xử lý đúng bước không? Hành động điều tra tiếp theo là gì?

## 12. Đáp án tự đối chiếu

### Bài 1

Dòng supplier đã phản ánh vào reconciliation R700 trong cơ chế FI-AP thông thường. Công nợ do ca là Có 40 triệu ở S700, được tổng hợp Có 40 triệu ở R700. Không có hai nghĩa vụ 40 triệu để cộng thành 80 triệu và không ghi thêm G/L trực tiếp để cập nhật.

### Bài 2

```text
Hạn chiết khấu: 11/11/2026
Net due: 01/12/2026
Chiết khấu: 80.000.000 × 1,5% = 1.200.000
Số trả đúng hạn: 78.800.000 VND
```

Posting date muộn 3 ngày không thay baseline đã xác nhận. Nếu tính sai từ 04/11, người học sẽ ra 14/11 và 04/12, lệch 3 ngày so với ca.

### Bài 3

Document total một phía là 110 triệu, trong giới hạn 200 triệu. AP item 110 triệu vượt giới hạn 90 triệu. Không cộng hai phía thành 220 triệu để gọi document limit bị vượt. Cần xử lý thẩm quyền phù hợp, không chia giả chứng từ để tránh giới hạn.

### Bài 4

```text
Supplier: min(60.000, 20.000.000 × 0,20%) = 40.000
User: min(30.000, 20.000.000 × 0,10%) = 20.000
Hiệu lực: min(40.000, 20.000) = 20.000 VND
```

18.000 trong giới hạn; 25.000 vượt. Kết quả còn cần tài khoản đích và các điều kiện xử lý khác đúng như đã chốt.

### Bài 5

Đọc term của PO, term/baseline trên invoice logistics và trên dòng FI; đối chiếu thời điểm thay master, logic đề xuất và thay đổi được cho phép. Master mới không chứng minh PO hoặc invoice cũ đã đổi. Cần phân biệt nguồn của hóa đơn theo PO với tuyến FI trực tiếp và xác định có lỗi thật hay đang kỳ vọng sai.

### Bài 6

Số dư ròng Có 300.000 VND. Trong partial payment chưa clear, invoice Có 15 triệu và payment Nợ 14,7 triệu có thể cùng mở; invoice chưa clear không chứng minh payment chưa ghi. Báo cáo chỉ cộng invoice Có sẽ cho 15 triệu, không phải số dư ròng.

### Bài 7

Không. 2 triệu là chiết khấu tính từ term/cơ sở, còn 20.000 là giới hạn chênh lệch clearing của ca. Cần kiểm tra hạn, baseline, base, rate, điều kiện user, phương pháp xử lý và tài khoản chiết khấu. Không dùng một ngưỡng để thay kiểm tra loại khác.

### Bài 8

Không xử lý đúng bước. Cần kiểm tra PO, invoice, giá/lượng, dữ liệu nhận hàng khi liên quan, tolerance MM-IV và lý do block. Xác nhận hóa đơn đã ghi, sau đó sửa hoặc phê duyệt/xử lý block theo quy trình. FI clearing tolerance không thay kiểm tra variance logistics.

## 13. Phiếu xác nhận trước khi bàn giao

- Reconciliation account đúng loại supplier và hợp lệ tại đúng company code chưa?
- Supplier/invoicing party có dữ liệu kế toán và gán đúng chưa?
- Payment term thực tế trên invoice đến từ đâu?
- Baseline, discount base, tỷ lệ và các ngày đã tính lại được chưa?
- Có day limit, ngày cố định, tháng cộng thêm, installment hoặc điều kiện đặc biệt cần ca riêng không?
- User có đúng tolerance group và quyền không?
- Giới hạn chứng từ, AP item và tỷ lệ chiết khấu đã được phân biệt chưa?
- Tolerance difference đã xét đủ số tiền, tỷ lệ, user, supplier, chiều và currency chưa?
- Tài khoản discount/difference và reason code liên quan đã đáp ứng thiết kế chưa?
- Invoice variance/payment block có đang bị nhầm với FI clearing tolerance không?
- Payment, clearing và số dư AP/G/L đã có bằng chứng đúng, không trùng chưa?
- Các thay đổi master/cấu hình đã được kiểm chứng với hóa đơn mới và dữ liệu đã ghi riêng chưa?

Kết quả thiết lập phải giải thích được hóa đơn ghi vào đâu, đến hạn thế nào và khoản chênh được xử lý ra sao. Khi ba câu hỏi này có bằng chứng trên cùng chứng từ, nhóm có thể bàn giao cấu hình cùng một quy trình vận hành có thể kiểm tra lại.
