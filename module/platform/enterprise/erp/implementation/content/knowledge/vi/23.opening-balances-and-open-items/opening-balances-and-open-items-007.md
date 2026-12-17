# Số dư tiền, đối chiếu ngân hàng và giao dịch chưa tất toán

## 1. Mục tiêu của bài học

Trong dự án **ERP_IMPLEMENTATION**, chuyển số dư tiền và các giao dịch ngân hàng đang mở là một phần quan trọng của chuyển đổi dữ liệu tài chính. Doanh nghiệp có thể có nhiều pháp nhân, tài khoản ngân hàng, đồng tiền, kênh thu/chi, ngân hàng điện tử và hệ thống thanh toán. Tại thời điểm cutover, một số giao dịch đã được ghi sổ nhưng chưa xuất hiện trên sao kê; một số lệnh đã gửi ngân hàng nhưng chưa có kết quả cuối; một số khoản tiền đã vào tài khoản nhưng chưa xác định được khách hàng hoặc hóa đơn cần phân bổ.

Nếu chỉ chuyển số dư tổng hợp của tài khoản tiền từ sổ cái sang ERP mới, nhóm dự án có thể làm mất khả năng đối chiếu các khoản đang đi đường. Nếu chuyển cả số dư tổng hợp và toàn bộ chi tiết chưa tất toán mà không phân định phần nào đã nằm trong số dư, hệ thống có thể ghi nhận trùng tiền, trùng công nợ hoặc trùng thanh toán.

Bài học thuộc chương **Dữ liệu chuyển kỳ**, hướng dẫn thiết kế và triển khai:

- Số dư tiền mặt, tiền gửi ngân hàng và các tài khoản tiền liên quan tại ngày chốt.
- Quan hệ giữa số dư sổ cái, sổ phụ ngân hàng và trạng thái giao dịch.
- Đối chiếu ngân hàng trước, trong và sau cutover.
- Các khoản thu/chi đang xử lý, tiền đang chuyển, khoản chưa phân bổ và giao dịch chưa tất toán.
- Mapping, migration, kiểm soát trùng, đối soát và xử lý ngoại lệ.
- Kiểm thử, cutover, go/no-go và hỗ trợ vận hành sau mở ERP.

Sau bài học, người học có thể:

1. Phân biệt số dư sổ cái, số dư sổ phụ và số dư khả dụng tại ngân hàng.
2. Xác định các khoản điều chỉnh khi đối chiếu ngân hàng.
3. Phân loại giao dịch đã ghi sổ, đã gửi ngân hàng, đã thực hiện, bị từ chối và chưa đối chiếu.
4. Thiết kế cách chuyển số dư đầu kỳ và các khoản chưa tất toán mà không ghi nhận trùng.
5. Xử lý tiền đang chuyển, khoản thu chưa phân bổ, lệnh chi chưa có kết quả và phí ngân hàng chưa ghi sổ.
6. Xây dựng bộ kiểm thử và tiêu chí nghiệm thu cho dữ liệu tiền và ngân hàng.

**Nguyên tắc:** Mỗi khoản tiền phải có số dư, đồng tiền, pháp nhân, tài khoản ngân hàng, trạng thái, tham chiếu và chủ sở hữu rõ ràng. Số dư mở đầu phải khớp với sổ cái đã chốt; các khoản chưa tất toán phải được chuyển cùng trạng thái và đường truy vết để tiếp tục xử lý đúng một lần.

## 2. Phân biệt các loại số dư

Không dùng chung khái niệm “số dư ngân hàng” cho mọi nguồn. Trong ERP và ngân hàng có thể tồn tại nhiều giá trị khác nhau:

| Khái niệm | Ý nghĩa | Nguồn tham chiếu |
| --- | --- | --- |
| **GL cash/bank balance** | Số dư tài khoản tiền gửi/tiền mặt trên sổ cái theo ledger và kỳ | General Ledger |
| **Cashbook balance** | Số dư theo các giao dịch tiền đã ghi nhận trong sổ phụ trợ/quy trình tiền của doanh nghiệp | Cash management/AP/AR/treasury tùy thiết kế |
| **Bank statement balance** | Số dư theo sao kê ngân hàng đến một thời điểm/ngày giá trị | Ngân hàng |
| **Available balance** | Số tiền ngân hàng cho phép sử dụng tại thời điểm tra cứu, có thể chịu ảnh hưởng bởi khoản phong tỏa, hạn mức hoặc giao dịch chờ | Ngân hàng |
| **Ledger/closing balance** | Số dư cuối ngày/kỳ theo cách ngân hàng hoặc ERP định nghĩa | Cần xác định rõ nguồn và thời điểm |
| **Opening balance** | Số dư được chuyển vào ERP tại mốc bắt đầu vận hành | Sổ đã chốt và gói migration được phê duyệt |
| **Unreconciled/open item** | Giao dịch chưa được ghép/đối chiếu hoặc chưa hoàn tất theo quy trình | Bank reconciliation/open transaction register |

Số dư khả dụng có thể khác số dư sao kê do giao dịch chờ, tiền phong tỏa, hạn mức thấu chi hoặc quy tắc ngân hàng. Không lấy available balance trên màn hình ngân hàng làm opening GL balance nếu chưa xác định đó là chỉ tiêu kế toán phù hợp.

### 2.1. Quan hệ giữa sổ cái và sao kê

Sổ cái ghi nhận nghiệp vụ theo chính sách kế toán và thời điểm hạch toán. Sao kê phản ánh giao dịch ngân hàng đã ghi nhận theo thời điểm ngân hàng xử lý. Hai bên có thể lệch tạm thời vì:

- Doanh nghiệp đã ghi nhận khoản thu nhưng ngân hàng chưa ghi có.
- Doanh nghiệp đã ghi nhận lệnh chi nhưng ngân hàng chưa trừ tiền.
- Ngân hàng đã thu phí hoặc trả lãi nhưng kế toán chưa ghi sổ.
- Ngân hàng đã ghi có tiền khách chuyển nhưng doanh nghiệp chưa xác định được chứng từ cần phân bổ.
- Giao dịch chuyển tiền giữa hai tài khoản đang đi đường.
- Giao dịch bị ngân hàng từ chối, hoàn trả hoặc đảo sau khi đã gửi.

Đối chiếu ngân hàng giải thích và xử lý các chênh lệch này; nó không có nghĩa phải ép số dư hai nguồn bằng nhau bằng một bút toán điều chỉnh tùy tiện.

## 3. Xác định phạm vi tiền và tài khoản ngân hàng

Trước khi trích xuất dữ liệu, lập danh mục tài khoản và loại số dư cần chuyển.

| Phạm vi | Ví dụ | Nội dung cần kiểm kê |
| --- | --- | --- |
| Tiền mặt | Quỹ VND, quỹ ngoại tệ tại văn phòng | Số dư quỹ, thủ quỹ, kiểm kê, chứng từ chưa ghi sổ |
| Tài khoản thanh toán | Tài khoản VND dùng thu/chi hàng ngày | Bank account, currency, statement, GL mapping |
| Tài khoản ngoại tệ | USD, EUR, SGD | Số tiền gốc, tỷ giá, giá trị ghi sổ, chênh lệch |
| Tài khoản tiền gửi có kỳ hạn | Tiền gửi kỳ hạn, tiền gửi có hạn chế rút | Kỳ hạn, lãi, ngày đáo hạn, phân loại kế toán |
| Tài khoản thấu chi | Overdraft hoặc hạn mức tín dụng | Số dư, hạn mức, lãi/phí, phân loại nợ |
| Tài khoản thu hộ/chi hộ | Payment gateway, ví, đơn vị trung gian | Số dư settlement, khoản đang đối soát, phí |
| Tài khoản thanh toán tập trung | Pooling, cash concentration | Quan hệ tài khoản, pháp nhân, giao dịch điều chuyển |
| Tài khoản ngân hàng đã đóng | Tài khoản cũ còn giao dịch lịch sử | Số dư bằng 0, giao dịch pending, quyền truy cập sao kê |

### 3.1. Bank account master

Mỗi tài khoản cần có:

- Mã tài khoản ERP và mã tài khoản tại ngân hàng.
- Tên ngân hàng, chi nhánh hoặc định danh tổ chức cung cấp dịch vụ.
- Pháp nhân sở hữu và company code.
- Đồng tiền tài khoản.
- Tài khoản GL liên kết và quy tắc hạch toán.
- Chủ tài khoản, mục đích sử dụng và trạng thái hoạt động.
- Quyền truy cập ngân hàng điện tử, người lập/duyệt lệnh.
- Phương thức nhận sao kê, định dạng, lịch và timezone.
- Ngày mở/đóng, hạn mức, điều kiện phong tỏa nếu có.
- Owner nghiệp vụ, owner dữ liệu và người phê duyệt.

Không chuyển tài khoản ngân hàng chỉ bằng số tài khoản. Cần xác minh pháp nhân sở hữu, currency, GL mapping và trạng thái hoạt động để tránh ghi nhận tiền vào sai đơn vị.

### 3.2. Phạm vi theo pháp nhân và đồng tiền

Đối chiếu và opening balance phải được thực hiện tối thiểu theo **pháp nhân + bank account + currency + ledger + cutoff**. Nếu cùng một ngân hàng có nhiều tài khoản hoặc một tài khoản phục vụ nhiều pháp nhân theo mô hình cash pooling, phải làm rõ quyền sở hữu và quy tắc phân bổ.

Không cộng trực tiếp số dư VND, USD và EUR thành một số tổng nếu chưa quy đổi theo chính sách đã xác nhận. Giữ cả số tiền gốc và giá trị ghi sổ/quy đổi.

## 4. Đối chiếu ngân hàng là gì?

**Bank reconciliation** là quy trình so sánh các giao dịch và số dư trong sổ doanh nghiệp với sao kê ngân hàng, xác định khoản đã khớp, khoản đang đi đường, khoản ngân hàng chưa ghi sổ, sai lệch và ngoại lệ cần xử lý.

Quy trình có hai mục tiêu:

1. **Xác nhận tính đầy đủ và chính xác:** tiền thu/chi được ghi nhận đúng, không bỏ sót, không trùng và đúng tài khoản.
2. **Xác định các khoản chưa hoàn tất:** giải thích chênh lệch theo từng giao dịch, có owner và thời hạn xử lý.

Đối chiếu không chỉ là phép tính số dư cuối. Một số dư tổng bằng nhau vẫn có thể che giấu hai giao dịch sai bù trừ nhau. Vì vậy, cần đối chiếu cả giao dịch, tham chiếu, ngày, số tiền, đồng tiền và trạng thái.

### 4.1. Những nhóm chênh lệch phổ biến

| Nhóm | Ví dụ | Cách xử lý thường gặp |
| --- | --- | --- |
| **Deposit in transit** | Doanh nghiệp ghi nhận khoản nộp/thu, ngân hàng chưa thể hiện trên sao kê | Theo dõi đến khi ngân hàng ghi có; xác minh nếu quá thời hạn |
| **Outstanding payment** | Doanh nghiệp đã ghi nhận khoản chi, ngân hàng chưa trừ tiền | Theo dõi lệnh/ủy nhiệm chi đến khi thanh toán, hủy hoặc hết hiệu lực |
| **Bank fee** | Ngân hàng đã trừ phí, sổ doanh nghiệp chưa ghi | Xác minh biểu phí và hạch toán đúng tài khoản |
| **Interest/credit** | Ngân hàng đã trả lãi hoặc ghi có khoản khác | Xác minh nguồn và ghi nhận |
| **Unidentified receipt** | Tiền vào tài khoản nhưng chưa rõ khách hàng/hóa đơn | Ghi nhận khoản thu chưa phân bổ theo policy, điều tra remittance |
| **Returned/rejected payment** | Ngân hàng từ chối hoặc hoàn trả lệnh chi | Cập nhật trạng thái, đảo/ghi nhận lại theo quy trình |
| **Transfer in transit** | Tài khoản A đã bị trừ, tài khoản B chưa được ghi có | Theo dõi tài khoản tiền đang chuyển |
| **Timing/value-date difference** | Ngày hạch toán và ngày giá trị khác nhau | Xác định cutoff và quy tắc ghi nhận |
| **Bank error** | Giao dịch bị ghi sai hoặc trùng ở ngân hàng | Liên hệ ngân hàng, giữ case và bằng chứng |
| **Book error** | Ghi nhầm tài khoản, số tiền hoặc ngày | Điều chỉnh sổ có phê duyệt và audit trail |

### 4.2. Luồng đối chiếu ngân hàng

~~~mermaid
flowchart TD
    A["Chốt pháp nhân, bank account, currency và cutoff"] --> B["Lấy GL/cashbook và sao kê ngân hàng"]
    B --> C["Import statement, kiểm tra sequence và số dư"]
    C --> D["Match theo transaction ID, reference và amount"]
    D --> E{"Còn giao dịch chưa khớp?"}
    E -->|Không| F["Đối chiếu số dư và ký xác nhận"]
    E -->|Có| G["Phân loại deposit, payment, fee, receipt, transfer"]
    G --> H["Xác minh trạng thái và ghi nhận điều chỉnh được duyệt"]
    H --> I["Cập nhật open item, owner và due date"]
    I --> J["Đối soát lại GL, statement và open item register"]
    J --> K{"Đạt cutoff và control total?"}
    K -->|Có| F
    K -->|Không| G
    F --> L["Nạp opening balance và open items vào ERP"]
    L --> M["SIT/UAT, go/no-go và hypercare"]
~~~

Sơ đồ thể hiện trình tự khái quát. Trong dự án thật, có thể thực hiện nhiều vòng match và điều chỉnh; mọi điều chỉnh phải có bằng chứng và người phê duyệt.

## 5. Công thức đối chiếu số dư

Có thể trình bày theo hai phía.

**Số dư sao kê đã điều chỉnh:**

\[
\begin{aligned}
\text{Adjusted bank balance}={}&\text{Statement balance}\\
&+\text{Deposits in transit}\\
&-\text{Outstanding payments}\\
&\pm\text{Bank-side corrections}
\end{aligned}
\]

**Số dư sổ tiền đã điều chỉnh:**

\[
\begin{aligned}
\text{Adjusted book balance}={}&\text{GL/cashbook balance}\\
&-\text{Unrecorded bank charges}\\
&+\text{Unrecorded bank credits}\\
&\pm\text{Book-side corrections}
\end{aligned}
\]

Sau khi xử lý các khoản điều chỉnh hợp lệ:

\[
\text{Adjusted bank balance}=\text{Adjusted book balance}
\]

Các khoản deposit in transit và outstanding payments thường đã được ghi trong sổ doanh nghiệp nhưng chưa xuất hiện trên sao kê. Bank fee hoặc interest đã xuất hiện trên sao kê nhưng chưa được ghi sổ. Phải kiểm tra bản chất và trạng thái trước khi đưa vào công thức; không dùng một khoản chênh lệch chung để ép hai số dư bằng nhau.

### 5.1. Ví dụ đối chiếu số dư

Giả định tại cutoff ngày 31/12:

| Khoản mục | Giá trị |
| --- | ---: |
| Số dư sao kê ngân hàng | 1.250.000.000 VND |
| Tiền đã ghi sổ, đang đi đường vào ngân hàng | +75.000.000 VND |
| Lệnh chi đã ghi sổ, chưa trừ trên sao kê | -42.000.000 VND |
| Số dư GL/cashbook trước điều chỉnh ngân hàng | 1.284.000.000 VND |
| Phí ngân hàng đã trừ, chưa ghi sổ | -1.500.000 VND |
| Lãi ngân hàng đã ghi có, chưa ghi sổ | +500.000 VND |

Số dư sao kê đã điều chỉnh:

\[
1.250.000.000+75.000.000-42.000.000
=1.283.000.000\ \text{VND}
\]

Số dư sổ đã điều chỉnh:

\[
1.284.000.000-1.500.000+500.000
=1.283.000.000\ \text{VND}
\]

Hai phía khớp ở **1.283.000.000 VND**. Phí ngân hàng và lãi ngân hàng cần được ghi sổ theo chính sách và tài khoản phù hợp; tiền đang đi đường và lệnh chi chưa được thanh toán tiếp tục là open items để theo dõi đến khi xuất hiện trên sao kê hoặc được xử lý ngoại lệ.

Ví dụ này chỉ minh họa cách tính. Doanh nghiệp phải xác nhận ngày cutoff, loại tài khoản, chính sách kế toán và cách hạch toán cụ thể.

## 6. Phân loại giao dịch ngân hàng chưa tất toán

Không phải mọi giao dịch chưa khớp sao kê đều có cùng bản chất. Cần phân loại theo trạng thái kỹ thuật và trạng thái nghiệp vụ.

### 6.1. Trạng thái giao dịch chi

| Trạng thái | Ý nghĩa | Cách xử lý khi migration |
| --- | --- | --- |
| Draft/proposed | Mới lập đề nghị, chưa được duyệt | Thường chưa phải lệnh ngân hàng; chuyển hay để lại tùy phạm vi |
| Approved | Đã duyệt nội bộ, chưa gửi ngân hàng | Kiểm tra có cần tiếp tục gửi ở ERP mới hay hủy tại nguồn |
| Generated | Đã tạo file/lệnh thanh toán | Xác minh đã gửi ra khỏi doanh nghiệp chưa |
| Submitted | Đã gửi ngân hàng/cổng thanh toán | Tra cứu trạng thái, không tự gửi lại |
| Accepted/received | Ngân hàng đã nhận lệnh về mặt kỹ thuật | Chưa đồng nghĩa đã thực thi/thanh toán |
| Processing/pending | Ngân hàng đang xử lý | Giữ trạng thái chờ và tham chiếu |
| Executed/settled | Ngân hàng đã thực hiện | Chờ sao kê/đối soát nếu chưa có dòng sao kê |
| Rejected | Ngân hàng từ chối | Xác định lý do, cập nhật trạng thái và xử lý công nợ |
| Returned/reversed | Giao dịch đã thực hiện nhưng bị hoàn trả/đảo | Ghi nhận hoàn trả theo quy trình, không coi là thanh toán cuối |
| Reconciled/cleared | Đã khớp sao kê và sổ | Đóng open item theo chính sách |
| Voided/cancelled | Lệnh được hủy hợp lệ | Giữ audit và bảo đảm không còn hiệu lực ở ngân hàng |

### 6.2. Trạng thái giao dịch thu

- **Expected:** Có khoản thu dự kiến từ khách hàng hoặc bên thứ ba.
- **Remittance advised:** Đã nhận thông tin chuyển tiền nhưng chưa thấy tiền vào.
- **Credited/unidentified:** Ngân hàng đã ghi có nhưng chưa xác định đối tượng.
- **Identified/unapplied:** Đã xác định khách hàng nhưng chưa phân bổ hóa đơn.
- **Partially applied:** Đã phân bổ một phần, còn số dư chưa xử lý.
- **Applied:** Đã phân bổ đầy đủ theo quy tắc.
- **Reversed/returned:** Khoản thu bị ngân hàng hoàn trả hoặc đảo.
- **Reconciled:** Dòng sao kê và bút toán đã được đối chiếu.

### 6.3. Trạng thái đối chiếu độc lập với trạng thái ngân hàng

Một lệnh có thể được ngân hàng thực hiện nhưng chưa được đối chiếu vì sao kê chưa về. Một khoản đã được đối chiếu ngân hàng có thể vẫn chưa phân bổ vào hóa đơn. Do đó nên theo dõi ít nhất:

1. **Execution status:** ngân hàng đã nhận/thực hiện/từ chối/hoàn trả?
2. **Accounting status:** đã ghi sổ, đảo, phân bổ hoặc còn treo?
3. **Reconciliation status:** đã khớp sao kê chưa?
4. **Business settlement status:** công nợ hoặc nghĩa vụ đã được tất toán chưa?

Không gộp bốn chiều này vào một trường status duy nhất.

## 7. Khoản thu đang đi đường và khoản thu chưa phân bổ

### 7.1. Deposit in transit

Ví dụ doanh nghiệp nhận tiền mặt hoặc séc từ khách và đã ghi nhận khoản nộp ngân hàng, nhưng ngân hàng chưa ghi có tại ngày chốt. Cần lưu:

- Deposit ID và nguồn thu.
- Bank account dự kiến nhận.
- Ngày lập phiếu nộp, ngày gửi và ngày giá trị dự kiến.
- Số tiền, đồng tiền và phí dự kiến nếu có.
- Danh sách chứng từ/khách hàng cấu thành khoản nộp.
- Trạng thái giao nhận và bằng chứng nộp.
- Dòng sao kê sẽ dùng để xác nhận khoản tiền vào.

Không tạo thêm một khoản thu mới khi sao kê xuất hiện nếu khoản đó đã được ghi sổ ở bước nộp tiền. Cần match sao kê với deposit in transit và đóng khoản đang đi đường.

### 7.2. Unidentified receipt

Tiền đã vào tài khoản nhưng chưa biết người trả hoặc chứng từ liên quan. Có thể do:

- Nội dung chuyển khoản không đủ.
- Khách trả gộp nhiều hóa đơn.
- Bên thứ ba thanh toán thay.
- Phí bị khấu trừ hoặc số tiền không khớp.
- Tiền hoàn trả/điều chỉnh không có tham chiếu rõ.

Quy trình nên:

1. Nhập dòng sao kê và giữ bank transaction ID.
2. Đưa vào tài khoản/nhóm khoản thu chưa xác định theo policy được duyệt.
3. Tra remittance advice, mã khách, nội dung chuyển khoản và số hóa đơn.
4. Gán owner AR/Cash application và thời hạn xử lý.
5. Phân bổ khi có bằng chứng; xử lý chênh lệch theo thẩm quyền.
6. Đối soát khoản treo và aging report định kỳ.

Không ghi giảm công nợ khách hàng chỉ vì có một khoản tiền vào cùng số tiền nếu chưa xác minh đúng khách và chứng từ.

### 7.3. Unapplied receipt

Đã xác định người trả nhưng chưa biết hóa đơn nào cần tất toán. Có thể giữ khoản thu ở trạng thái chưa phân bổ theo quy trình cash application. Khi phân bổ, lưu quan hệ receipt-to-invoice, số tiền phân bổ, phần còn lại, chiết khấu/phí và người duyệt.

Nếu khách trả một lần cho nhiều hóa đơn, một receipt có thể liên kết nhiều open items. Nếu nhiều khoản thu thanh toán một hóa đơn, cần hỗ trợ phân bổ nhiều-nhiều và giữ lịch sử.

## 8. Lệnh chi chưa tất toán và thanh toán đang chờ

Lệnh chi đã tạo hoặc gửi ngân hàng nhưng chưa có trạng thái cuối là rủi ro lớn khi cutover. Nếu chuyển sang ERP mới và gửi lại mà không tra cứu, doanh nghiệp có thể trả tiền hai lần.

### 8.1. Phân loại theo mức độ cam kết

| Tình trạng | Câu hỏi xác minh | Hành động |
| --- | --- | --- |
| Đề nghị chưa duyệt | Đã tạo nghĩa vụ thanh toán chưa? | Chuyển đề nghị hoặc tạo lại theo quy trình ERP |
| Đã duyệt, chưa gửi | Có lệnh/file đã phát hành chưa? | Hủy/đóng ở legacy hoặc bàn giao có kiểm soát |
| Đã gửi, chưa có ACK | Ngân hàng/cổng đã nhận chưa? | Tra cứu bằng end-to-end ID trước khi gửi lại |
| Đã nhận, đang xử lý | Ngân hàng đã chấp nhận lệnh về kỹ thuật hay đã thực hiện? | Giữ pending, xác minh kết quả |
| Đã thực hiện, chưa có sao kê | Có mã giao dịch ngân hàng và ngày giá trị không? | Chuyển trạng thái executed, chờ statement match |
| Bị từ chối | Tiền đã bị trừ chưa? Lý do gì? | Xử lý lỗi, kiểm tra số dư và tạo lệnh mới sau phê duyệt |
| Bị hoàn trả | Khoản hoàn đã vào tài khoản chưa? | Theo dõi receivable/return và đảo theo policy |

### 8.2. Khi timeout hoặc mất ACK

Nếu hệ thống gửi lệnh thanh toán nhưng timeout trước khi nhận phản hồi:

1. Giữ trạng thái **unknown/pending**, không kết luận thất bại.
2. Tra cứu ngân hàng bằng end-to-end ID, instruction ID, số tiền, tài khoản và ngày gửi.
3. Kiểm tra trạng thái trên ngân hàng hoặc kênh xác nhận chính thức.
4. Nếu ngân hàng đã nhận/thực hiện, cập nhật trạng thái từ kết quả tra cứu; không gửi lại.
5. Nếu ngân hàng xác nhận chưa nhận và lệnh không tồn tại, xử lý gửi lại theo quyền và idempotency policy.
6. Nếu không thể xác định, chuyển exception cho Treasury/Banking owner; không để job retry vô hạn.

**Không coi timeout là bằng chứng lệnh chưa được thực hiện.** Phải xác minh trước khi tạo một lệnh thanh toán khác.

### 8.3. Giữ các khóa đối chiếu

Lưu payment proposal ID, payment batch ID, instruction ID, end-to-end ID, bank transaction ID, beneficiary reference, amount/currency, value date, bank account và correlation ID. Những khóa này giúp nối ERP, middleware, ngân hàng và sao kê.

## 9. Tiền đang chuyển giữa các tài khoản

Chuyển tiền giữa hai tài khoản của cùng doanh nghiệp có thể tạo chênh lệch thời gian: ngân hàng A đã trừ nhưng ngân hàng B chưa ghi có.

### 9.1. Tài khoản tiền đang chuyển

Một mô hình kế toán thường dùng tài khoản clearing/in-transit để theo dõi:

- Khi ghi nhận chuyển tiền theo điều kiện chính sách: Nợ tiền đang chuyển, Có ngân hàng A.
- Khi tiền vào tài khoản B: Nợ ngân hàng B, Có tiền đang chuyển.

Tài khoản tiền đang chuyển phải được đối soát đến khi về 0 hoặc còn các khoản có lý do và tuổi treo được chấp nhận. Thời điểm ghi nhận bút toán phụ thuộc chính sách và sự kiện xác nhận, không mặc định là thời điểm người dùng tạo lệnh.

### 9.2. Chuyển tiền khác đồng tiền

Nếu chuyển giữa tài khoản VND và USD hoặc giữa các đồng tiền:

- Lưu số tiền nguồn, số tiền đích và currency pair.
- Ghi tỷ giá, nguồn tỷ giá và ngày áp dụng theo policy.
- Tách phí ngân hàng và chênh lệch tỷ giá.
- Giữ tham chiếu cùng một transfer ID ở hai phía.
- Đối chiếu số tiền thực trừ và thực nhận, không chỉ số tiền dự kiến.

### 9.3. Không nhầm transfer với payment cho nhà cung cấp

Chuyển tiền giữa tài khoản của doanh nghiệp không làm giảm công nợ nhà cung cấp. Payment cho vendor có đối tượng thụ hưởng và nghĩa vụ riêng. Mapping tài khoản clearing và loại giao dịch phải phân biệt rõ để báo cáo tiền và công nợ không bị sai.

## 10. Phí ngân hàng, lãi và giao dịch điều chỉnh

Các khoản ngân hàng ghi trên sao kê nhưng chưa có chứng từ nội bộ cần được xử lý theo quy trình:

- Phí chuyển tiền, phí duy trì, phí dịch vụ.
- Lãi tiền gửi hoặc lãi thấu chi.
- Thuế/khấu trừ liên quan phí/lãi nếu áp dụng.
- Điều chỉnh, hoàn phí, chargeback hoặc khoản thu khác.

### 10.1. Quy trình ghi nhận

1. Import statement line và phân loại bank transaction code.
2. Xác định khoản đã có chứng từ ERP hay chưa.
3. Nếu chưa, xác minh biểu phí/hợp đồng/đối tượng và tài khoản GL.
4. Tạo journal hoặc bank transaction theo workflow được duyệt.
5. Kiểm tra đồng tiền, ngày hạch toán, ngày giá trị và thuế nếu có.
6. Match lại dòng sao kê với bút toán mới.

Không tự động hạch toán mọi dòng chưa match vào một tài khoản chi phí chung. Một khoản ghi có có thể là khách hàng thanh toán, hoàn tiền, tiền vay, chuyển nội bộ hoặc lãi; cần phân loại trước khi post.

### 10.2. Khoản chưa rõ bản chất

Nếu chưa xác định được nội dung, sử dụng quy trình suspense/unidentified theo policy, có owner và hạn xử lý. Tài khoản tạm không phải nơi để treo vô thời hạn. Báo cáo aging cần nêu số tiền, currency, bank transaction ID, ngày phát sinh và người chịu trách nhiệm.

## 11. Thiết kế dữ liệu opening balance

Gói dữ liệu đầu kỳ phải phản ánh cả số dư GL và các chi tiết cần thiết để tiếp tục đối chiếu.

### 11.1. Các lớp dữ liệu

| Lớp | Dữ liệu | Mục đích |
| --- | --- | --- |
| Bank account master | Tài khoản, pháp nhân, currency, GL mapping | Xác định nơi ghi nhận |
| GL opening balance | Số dư đầu kỳ theo ledger/account/currency | Bắt đầu sổ kế toán trên ERP |
| Bank statement opening | Số dư sao kê, statement ID/sequence, ngày chốt | Làm mốc đối chiếu |
| Outstanding bank items | Deposit in transit, outstanding payment, fee/credit chưa ghi sổ | Tiếp tục theo dõi chênh lệch |
| Open payment/receipt | Lệnh chi, khoản thu, trạng thái và tham chiếu | Tiếp tục xử lý nghiệp vụ |
| Transfer in transit | Chuyển khoản giữa tài khoản đang chờ | Không mất dấu tiền |
| Unapplied/unidentified | Khoản thu chưa phân bổ/xác định | Tiếp tục cash application |
| Cross-reference | Source ID, target ID, bank ID, document ID | Truy vết và chống trùng |

### 11.2. Tránh ghi nhận hai lần số dư

Có hai cách tổ chức migration phổ biến, tùy khả năng ERP:

**Cách A – Chuyển số dư GL và open items riêng biệt có mapping kiểm soát:** số dư tổng hợp được nạp vào GL; các khoản đang đi đường được nạp vào sổ theo dõi/clearing hoặc bảng open item không tạo thêm bút toán làm tăng số dư GL lần nữa. Khi sao kê mới xuất hiện, hệ thống match và đóng open item.

**Cách B – Chuyển chi tiết giao dịch tạo nên số dư:** các giao dịch mở được nạp vào subledger/clearing theo cách ERP tự sinh bút toán; phần opening GL tương ứng phải được loại trừ hoặc thiết kế để không cộng trùng. Tổng GL sau nạp phải khớp số dư đã chốt.

Không trộn hai cách mà không xác định bút toán nào tạo số dư. Thiết kế phải thể hiện rõ **open item nào đã nằm trong opening GL, open item nào cần phát sinh bút toán mới khi xử lý tiếp**.

### 11.3. Trường dữ liệu tối thiểu cho open bank item

- Source system và source transaction ID.
- Company code/legal entity và ledger.
- Bank account ID và currency.
- Transaction type và trạng thái tại cutoff.
- Document/payment/receipt/transfer ID.
- Bank transaction ID/end-to-end ID nếu có.
- Original amount, remaining amount và currency.
- Posting date, transaction date, value date và cutoff status.
- Counterparty/beneficiary/customer/vendor nếu xác định.
- GL account/clearing account và accounting reference.
- Expected settlement date và aging bucket.
- Reconciliation status, exception ID và owner.

## 12. Xác định cutoff cho tiền và ngân hàng

Ngày cutoff phải thống nhất giữa sổ kế toán, ngân hàng, pháp nhân và timezone.

### 12.1. Các mốc ngày khác nhau

| Mốc | Ý nghĩa | Cần xác định |
| --- | --- | --- |
| Transaction date | Ngày giao dịch phát sinh | Theo nguồn nào và timezone nào? |
| Posting date | Ngày ghi sổ trong ERP/legacy | Có được backdate không? |
| Value date | Ngày ngân hàng tính giá trị/lãi | Có khác ngày sao kê không? |
| Statement date | Ngày kỳ sao kê hoặc ngày chốt | Statement sequence và số dư đầu/cuối |
| Settlement date | Ngày tiền thực sự được thanh toán/nhận | Theo xác nhận ngân hàng hay bên trung gian? |
| Cutoff date/time | Ranh giới chuyển đổi | Ai phê duyệt và quy tắc cho giao dịch đang chạy? |
| ERP opening date | Ngày bắt đầu ghi nhận trên ERP mới | Tránh khoảng trống hoặc ghi nhận trùng |

### 12.2. Quy tắc tại thời điểm chốt

Với mỗi loại giao dịch, xác định:

- Đã ghi sổ ở legacy chưa?
- Đã gửi ngân hàng chưa?
- Ngân hàng đã nhận/thực hiện chưa?
- Đã xuất hiện trên sao kê chưa?
- Có cần chuyển open item hay chỉ chuyển số dư?
- Hệ thống nào có quyền tiếp tục xử lý sau cutoff?

Không dùng một điều kiện duy nhất theo posting date cho tất cả giao dịch. Ví dụ lệnh thanh toán đã gửi trước cutoff nhưng ngân hàng thực hiện sau cutoff cần được theo dõi xuyên hệ thống và xác minh trước khi replay.

## 13. Quy trình đối chiếu ngân hàng trước cutover

Trước khi chuyển, nhóm dự án nên làm sạch và đối chiếu lịch sử đủ để xác định open items tại cutoff.

1. Kiểm kê tất cả tài khoản ngân hàng, tiền mặt và tài khoản trung gian trong phạm vi.
2. Thu thập sao kê đến ngày chốt dự kiến, xác định statement ID/sequence và timezone.
3. Trích xuất sổ cái, cashbook, payment/receipt register và giao dịch chưa đối chiếu.
4. Match tự động theo khóa tin cậy; lập danh sách unmatched.
5. Phân loại deposit in transit, outstanding payment, fee, interest, transfer và unidentified receipt.
6. Xác minh các khoản treo lâu ngày, khoản bị trả lại và lệnh đang chờ.
7. Ghi bút toán điều chỉnh hợp lệ và phê duyệt.
8. Chốt GL balance, statement balance, adjusted balance và open item register.
9. Data owner/Finance ký xác nhận bộ số dư chuyển kỳ.

### 13.1. Chất lượng đối chiếu

Không chỉ nhìn tỷ lệ auto-match. Cần theo dõi:

- Tỷ lệ giao dịch khớp chính xác theo số lượng và giá trị.
- Tỷ lệ unmatched theo tuổi và giá trị.
- Số lượng duplicate bank transaction.
- Số giao dịch có sai lệch currency/amount/reference.
- Số lệnh payment/receipt chưa có trạng thái cuối.
- Số khoản suspense/unidentified và thời gian tồn tại.
- Số dư GL so với adjusted statement balance.

## 14. Nạp sao kê và quy tắc matching

ERP có thể nhận sao kê qua file, API hoặc cổng ngân hàng. Hợp đồng sao kê cần quy định:

- Bank account và currency.
- Statement ID/sequence và kỳ sao kê.
- Opening/closing balance.
- Transaction ID/reference.
- Transaction date, value date, booking date.
- Debit/credit indicator.
- Amount/currency.
- Counterparty, remittance information và bank transaction code.
- Reversal/return indicator.
- Encoding, format, timezone và quy tắc import.

### 14.1. Thứ tự matching

Có thể thiết kế matching theo mức độ tin cậy:

1. Bank transaction ID hoặc end-to-end ID trùng chính xác.
2. Payment/receipt reference và bank account trùng.
3. Số tiền, currency, ngày trong tolerance và counterparty phù hợp.
4. Remittance/reference text theo quy tắc đã xác minh.
5. Match thủ công có người duyệt với lý do và bằng chứng.

Không tự động match chỉ dựa vào số tiền và ngày nếu có nhiều giao dịch cùng giá trị. Với khoản giá trị lớn hoặc nhạy cảm, yêu cầu thêm reference hoặc phê duyệt.

### 14.2. Một-nhiều và nhiều-một

Một dòng sao kê có thể thanh toán nhiều hóa đơn; một hóa đơn có thể được thanh toán nhiều lần. Cần hỗ trợ allocation relationship và lưu:

- Tổng số tiền sao kê.
- Danh sách chứng từ được phân bổ.
- Số tiền phân bổ từng chứng từ.
- Phí/chiết khấu/khấu trừ.
- Phần còn lại chưa phân bổ.
- Người và thời điểm xác nhận.

Không ép một dòng sao kê khớp một chứng từ nếu thực tế là khoản thanh toán gộp.

## 15. Giao dịch ngoại tệ và số dư ngân hàng

Với tài khoản ngoại tệ, phải giữ:

- Số dư gốc theo đồng tiền tài khoản.
- Giá trị ghi sổ theo đồng tiền của ledger.
- Tỷ giá và loại tỷ giá được áp dụng.
- Ngày đánh giá lại và chênh lệch tỷ giá nếu có.
- Phí, lãi, chuyển khoản và giao dịch chưa tất toán theo currency.

Không cộng số dư USD và VND thành một số nếu không quy đổi theo chính sách. Khi chuyển open items, giữ original amount và carrying amount để tiếp tục thanh toán/đối chiếu.

### 15.1. Đối chiếu theo currency

Mỗi bank account thường có một đồng tiền giao dịch chính; nếu sao kê có khoản quy đổi hoặc phí bằng đồng tiền khác, cần mapping rõ. Đối chiếu số tiền gốc với dòng sao kê đúng currency trước khi tính chênh lệch quy đổi.

### 15.2. Chênh lệch tỷ giá

Chênh lệch có thể phát sinh khi:

- Khoản phải thu/phải trả ngoại tệ được thanh toán ở tỷ giá khác.
- Số dư tiền ngoại tệ được đánh giá lại cuối kỳ.
- Ngân hàng thực hiện chuyển đổi ngoại tệ với tỷ giá và phí thực tế khác tỷ giá dự kiến.

Tách chênh lệch giao dịch, phí ngân hàng và chênh lệch quy đổi theo policy. Không điều chỉnh số tiền gốc của sao kê chỉ để làm khớp giá trị VND trên GL.

## 16. Tiền mặt và quỹ

Mặc dù trọng tâm là ngân hàng, opening cash balance có thể bao gồm quỹ tiền mặt:

- Quỹ theo địa điểm, thủ quỹ và đồng tiền.
- Số dư sổ quỹ tại cutoff.
- Biên bản kiểm kê và chênh lệch kiểm kê.
- Phiếu thu/chi đã lập nhưng chưa ghi sổ hoặc chưa giao nhận.
- Tiền đang nộp ngân hàng.
- Khoản tạm ứng hoặc khoản giữ hộ không thuộc tiền quỹ thực tế.

Số dư sổ quỹ cần được đối chiếu với kiểm kê vật chất và chứng từ. Không chuyển một khoản tạm ứng nhân viên vào cash balance nếu bản chất đã là khoản phải thu/ứng trước.

### 16.1. Quy tắc chuyển quỹ

Xác định quỹ nào tiếp tục hoạt động, quỹ nào đóng, ai là thủ quỹ ở ERP, hạn mức tồn quỹ, người duyệt và cách kiểm kê sau go-live. Nếu có ngoại tệ, ghi số tiền gốc và quy đổi theo chính sách.

## 17. Xử lý giao dịch hoàn trả, đảo và chargeback

Giao dịch đã gửi hoặc đã xuất hiện trên sao kê vẫn có thể bị trả lại hoặc đảo sau đó.

### 17.1. Payment return

Nếu ngân hàng trả lại khoản thanh toán:

- Giữ payment instruction gốc và bank transaction reference.
- Ghi nhận trạng thái returned/rejected và lý do.
- Xác định tiền đã quay lại tài khoản chưa.
- Đảo hoặc ghi nhận bút toán theo quy trình được duyệt.
- Mở lại công nợ phải trả nếu nghĩa vụ chưa được thanh toán.
- Chỉ tạo lệnh mới sau khi xác minh nguyên nhân và phê duyệt.

### 17.2. Receipt reversal/chargeback

Nếu khoản thu bị hoàn trả hoặc chargeback:

- Liên kết dòng hoàn trả với receipt ban đầu.
- Xác định hóa đơn đã được tất toán chưa.
- Khôi phục open receivable hoặc ghi nhận khoản phải thu khác theo policy.
- Xác minh phí/chargeback và bằng chứng ngân hàng.
- Đảm bảo báo cáo cash application và bank reconciliation phản ánh đúng.

Không xóa giao dịch gốc. Dùng reversal/return record có liên kết để giữ lịch sử và audit.

## 18. Migration rehearsal và cutover

### 18.1. Các vòng diễn tập

- **Mock 1:** Kiểm kê bank account, GL mapping, statement import và xác định open items.
- **Mock 2:** Chuyển opening balances, deposit in transit, outstanding payments, transfers và unidentified receipts; đối soát.
- **Mock 3:** Diễn tập gần production với statement cuối, cutoff, giao dịch pending, final reconciliation, quyền và go/no-go.

Mỗi vòng phải đo thời gian extract, mapping, import, xử lý exception, đối chiếu và sign-off.

### 18.2. Trình tự cutover tham khảo

1. Chốt lịch giao dịch và thông báo cho Treasury/AP/AR/Operations.
2. Xác nhận bank statement cuối và số dư GL tại cutoff.
3. Chốt payment/receipt/transfer register và in-flight transactions.
4. Ngừng hoặc giới hạn tạo lệnh trên legacy theo kế hoạch; kiểm soát tài khoản dịch vụ.
5. Tra cứu các lệnh đã gửi nhưng chưa có ACK cuối.
6. Trích xuất opening balances và open items theo từng bank account/currency.
7. Nạp ERP, kiểm tra mapping và đối soát GL/subledger.
8. Import sao kê cần thiết và match các khoản đã có bằng chứng.
9. Xác nhận khoản treo, ngoại lệ và owner.
10. Phê duyệt go/no-go, chuyển quyền vận hành và mở thanh toán/thu tiền trên ERP.
11. Theo dõi sao kê đầu tiên và giao dịch đầu tiên trong hypercare.

### 18.3. Điều kiện hoãn go-live

Có thể phải hoãn mở phạm vi nếu:

- Không xác định được số dư GL hoặc sao kê tại cutoff.
- Có khoản chi giá trị lớn đang pending mà không xác minh được ngân hàng đã nhận/thực hiện hay chưa.
- Opening balance và open items bị ghi trùng hoặc không khớp.
- Tài khoản ngân hàng/GL mapping sai pháp nhân hoặc currency.
- Các khoản transfer in transit không có tham chiếu hai đầu.
- Khoản thu chưa xác định hoặc khoản suspense vượt ngưỡng được phê duyệt.
- Người dùng không có quyền phù hợp hoặc lệnh thanh toán không qua maker-checker.
- Không có quy trình import sao kê, match và xử lý ngoại lệ sau mở.

## 19. Kiểm soát nội bộ và phân quyền

Quy trình tiền và ngân hàng cần phân tách nhiệm vụ vì có rủi ro gian lận, thanh toán trùng và sửa dữ liệu tài chính.

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| Treasury | Quản lý tài khoản, thanh khoản, lệnh chuyển và quan hệ ngân hàng |
| AP | Chuẩn bị thanh toán nhà cung cấp và đối chiếu công nợ |
| AR/Cash application | Nhận tiền, xác định người trả và phân bổ hóa đơn |
| Bank reconciliation accountant | Import sao kê, matching và xử lý ngoại lệ |
| GL accountant/controller | Xác nhận số dư, bút toán và đối soát GL |
| Bank administrator | Quản trị quyền ngân hàng điện tử theo phân quyền |
| IT/integration | Vận hành kết nối, mapping, log và monitoring |
| Data owner | Xác nhận bank master, reference và chất lượng dữ liệu |
| PM/PMO | Điều phối cutoff, rehearsal, RAID và go/no-go |

### 19.1. Maker-checker

- Người tạo lệnh không tự duyệt lệnh vượt thẩm quyền.
- Người import sao kê không tự sửa số dư nguồn.
- Người tạo/sửa bank master hoặc beneficiary không tự phê duyệt nếu chính sách yêu cầu kiểm soát kép.
- Quyền hoàn tác, hủy và phát lại payment phải được giới hạn.
- Tài khoản dịch vụ ngân hàng có quyền tối thiểu và được quản lý secret.
- Thay đổi tài khoản thụ hưởng phải có xác minh độc lập theo quy trình doanh nghiệp.

### 19.2. Audit trail

Ghi user/service account, timestamp, before/after, bank transaction ID, payment/receipt ID, approval, reason code và evidence. Không cho phép sửa/xóa lịch sử đối chiếu mà không để lại dấu vết.

## 20. Báo cáo quản trị và đối soát

Các báo cáo sau giúp quản lý số dư và khoản chưa tất toán:

| Report ID | Báo cáo | Nội dung |
| --- | --- | --- |
| **BANK-01** | Bank account opening balance | Số dư theo pháp nhân, tài khoản, currency, ledger và cutoff |
| **BANK-02** | Bank reconciliation summary | GL, statement, adjusted balances và chênh lệch |
| **BANK-03** | Outstanding payments | Lệnh chi chưa clear, trạng thái ngân hàng, tuổi treo |
| **BANK-04** | Deposits in transit | Khoản thu/nộp đã ghi sổ nhưng chưa lên sao kê |
| **BANK-05** | Unidentified/unapplied receipts | Khoản thu chưa xác định/phân bổ, aging và owner |
| **BANK-06** | Transfers in transit | Tài khoản nguồn/đích, số tiền, trạng thái và ngày dự kiến |
| **BANK-07** | Returned/rejected transactions | Lệnh bị từ chối/hoàn trả, lý do và cách xử lý |
| **BANK-08** | Bank statement import control | Statement ID, số dòng, opening/closing balance, duplicate/error |
| **BANK-09** | Suspense and exception aging | Khoản treo, owner, hạn xử lý và phê duyệt |
| **BANK-10** | GL-to-bank control | Số dư GL/subledger và kết quả đối chiếu theo kỳ |

### 20.1. Nguyên tắc báo cáo

- Hiển thị currency và thời điểm chốt trên mọi số dư.
- Phân biệt số dư gốc, số dư quy đổi và available balance nếu có.
- Không cộng số dư khác currency nếu không quy đổi.
- Có drill-down từ tổng số đến bank transaction/document ID.
- Tách matched, unmatched, pending, rejected, returned và exception.
- Báo cáo aging theo ngày phát sinh và ngày dự kiến tất toán.
- Có lịch sử người xử lý và người phê duyệt.

## 21. Tình huống thực hành: chuyển số dư ngân hàng và open items

### 21.1. Bối cảnh

Pháp nhân VN01 chuyển từ phần mềm kế toán cũ sang ERP mới. Tại cutoff 31/12, tài khoản ngân hàng VND có:

- Số dư sao kê cuối ngày: **1.250.000.000 VND**.
- Số dư GL/cashbook trước điều chỉnh: **1.266.000.000 VND**.
- Khoản nộp tiền đã ghi sổ nhưng chưa lên sao kê: **75.000.000 VND**.
- Lệnh chi đã ghi sổ nhưng ngân hàng chưa trừ: **42.000.000 VND**.
- Phí ngân hàng trên sao kê chưa ghi sổ: **1.500.000 VND**.
- Lãi ngân hàng trên sao kê chưa ghi sổ: **500.000 VND**.

Ngoài ra có ba giao dịch:

1. Payment P-1001 trị giá **30.000.000 VND** đã gửi ngân hàng, trạng thái pending, chưa có ACK cuối.
2. Receipt R-2001 trị giá **18.000.000 VND** đã vào sao kê nhưng chưa xác định khách hàng.
3. Transfer T-3001 trị giá **12.000.000 VND** đã bị trừ ở tài khoản A nhưng tài khoản B chưa ghi có.

Giả định khoản 75 triệu và 42 triệu đã được ghi nhận trong sổ; payment P-1001 thuộc phần outstanding payment 42 triệu. Receipt R-2001 nằm trong sao kê nhưng chưa được ghi nhận vào cashbook nên phải cộng vào phía sổ khi đối chiếu. Transfer T-3001 đã được ghi nhận vào tài khoản tiền đang chuyển theo policy; sao kê tài khoản A đã thể hiện khoản trừ, nhưng tài khoản B chưa ghi có. Transfer này không thuộc 42 triệu outstanding payment. Các số liệu được cung cấp chỉ để minh họa đối chiếu.

### 21.2. Đối chiếu số dư

Số dư sao kê điều chỉnh:

\[
1.250.000.000+75.000.000-42.000.000
=1.283.000.000\ \text{VND}
\]

Số dư sổ điều chỉnh, bao gồm khoản thu R-2001 đã có trên sao kê nhưng chưa ghi sổ:

\[
1.266.000.000-1.500.000+500.000+18.000.000
=1.283.000.000\ \text{VND}
\]

Hai phía khớp ở 1.283.000.000 VND. Tuy nhiên, việc khớp số dư không làm cho ba giao dịch riêng lẻ tự động hoàn tất:

- P-1001 phải được tra cứu trạng thái ngân hàng trước khi gửi lại.
- R-2001 được giữ là khoản thu chưa xác định/ chưa phân bổ theo policy; không tự ghi giảm công nợ khách hàng.
- T-3001 tiếp tục được theo dõi ở tài khoản tiền đang chuyển đến khi tài khoản B ghi có và hai phía được đối chiếu.

### 21.3. Dữ liệu cần chuyển

| Đối tượng | Dữ liệu cần giữ | Trạng thái đích ban đầu |
| --- | --- | --- |
| Bank account VN01 | Bank account ID, currency VND, GL account, pháp nhân | Active |
| Opening GL | Số dư theo ledger/cutoff và bút toán mở đầu | Posted/approved |
| Statement opening | Statement date, statement ID, opening/closing balance | Imported/controlled |
| Deposit in transit | Deposit ID, 75 triệu, nguồn thu, ngày nộp | Open/unmatched |
| Outstanding payment P-1001 | Instruction ID, 30 triệu, end-to-end ID, trạng thái pending | Unknown/pending until bank inquiry |
| Receipt R-2001 | Bank transaction ID, 18 triệu, nội dung sao kê | Unidentified/unapplied |
| Transfer T-3001 | Transfer ID, tài khoản A/B, 12 triệu, hai tham chiếu | In transit |
| Bank fee/interest | Statement line, GL mapping và approval | Chờ journal/match theo policy |

Không nạp lại P-1001 thành lệnh chi mới. Không ghi thêm 75 triệu vào GL nếu số tiền đó đã nằm trong opening balance. Không tạo thêm receipt 18 triệu khi import sao kê nếu dòng đó đã được lưu trong statement register; chỉ phân loại và hạch toán theo đúng quy trình.

## 22. Bài tập độc lập: xử lý khoản tiền chưa tất toán

**Bối cảnh:** Một pháp nhân chuyển sang ERP mới với một tài khoản VND. Tại cutoff:

- Số dư GL/cashbook: **820.000.000 VND**.
- Số dư sao kê: **790.000.000 VND**.
- Deposit in transit đã ghi sổ: **45.000.000 VND**.
- Outstanding payment đã ghi sổ: **20.000.000 VND**.
- Phí ngân hàng chưa ghi sổ: **2.000.000 VND**.
- Lãi ngân hàng chưa ghi sổ: **1.000.000 VND**.

Ngoài ra:

- Payment P-501 trị giá **12.000.000 VND** đã gửi ngân hàng nhưng timeout, chưa rõ ngân hàng đã nhận hay chưa.
- Receipt R-601 trị giá **9.000.000 VND** đã có trên sao kê nhưng chưa xác định người trả.
- Transfer T-701 trị giá **5.000.000 VND** đã trừ ở tài khoản nguồn, tài khoản đích chưa ghi có.

**Nhiệm vụ:**

1. Tính adjusted bank balance và adjusted book balance.
2. Xác định hai phía có khớp không.
3. Phân loại P-501, R-601 và T-701 theo trạng thái.
4. Nêu hành động cần làm trước khi chuyển các open items sang ERP.
5. Chỉ ra điều kiện nào khiến nhóm cutover không được tự động gửi lại P-501.
6. Đề xuất báo cáo và test case để chứng minh dữ liệu đầu kỳ đúng.

### 22.1. Gợi ý tự đối chiếu

Adjusted bank balance:

\[
790.000.000+45.000.000-20.000.000
=815.000.000\ \text{VND}
\]

Adjusted book balance:

\[
820.000.000-2.000.000+1.000.000
=819.000.000\ \text{VND}
\]

Hai phía còn chênh:

\[
819.000.000-815.000.000
=4.000.000\ \text{VND}
\]

Vì vậy, chưa được kết luận đối chiếu đạt. Cần tìm giao dịch hoặc sai lệch 4 triệu còn thiếu trong dữ kiện/nguồn trước khi ký xác nhận. Không tự tạo bút toán điều chỉnh 4 triệu vào suspense chỉ để làm hai phía bằng nhau nếu chưa có bằng chứng và phê duyệt.

Phân loại:

- P-501: payment submitted/unknown outcome. Tra cứu ngân hàng theo instruction/end-to-end ID và tài khoản; không gửi lại khi chưa xác nhận lệnh cũ chưa được nhận/thực hiện.
- R-601: bank credited/unidentified receipt. Giữ dòng sao kê và đưa vào quy trình xác định/phân bổ có owner.
- T-701: transfer in transit. Giữ transfer ID và tham chiếu hai tài khoản, theo dõi đến khi tài khoản đích ghi có.

Điều kiện không được gửi lại P-501: chưa có xác nhận chính thức rằng ngân hàng không nhận hoặc không thực hiện lệnh; lệnh có thể đã được xử lý nhưng ACK bị mất. Báo cáo cần có GL/statement reconciliation, pending payment, unidentified receipt, transfer in transit, exception aging và bank statement import control.

Test case cần bao gồm: số dư khớp/không khớp; duplicate statement; timeout sau khi ngân hàng nhận lệnh; payment rejected/returned; receipt chưa phân bổ; transfer hai tài khoản lệch ngày; fee/interest chưa ghi sổ; migration rerun không tạo giao dịch trùng.

## 23. Kiểm thử SIT/UAT và tiêu chí nghiệm thu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **BANK-T01** | Nạp opening balance theo bank account/currency | GL, ledger, pháp nhân và số dư mở đầu đúng |
| **BANK-T02** | Import statement có opening/closing balance | Tổng số dòng và số dư khớp manifest |
| **BANK-T03** | Deposit in transit xuất hiện trên sao kê kỳ sau | Match khoản đang mở, không ghi thu lần hai |
| **BANK-T04** | Outstanding payment được ngân hàng clear | Match đúng payment và đóng open item |
| **BANK-T05** | Payment timeout sau khi ngân hàng nhận lệnh | Tra cứu trạng thái, không tạo lệnh trùng |
| **BANK-T06** | Payment bị reject | Cập nhật trạng thái, xử lý công nợ theo policy |
| **BANK-T07** | Payment bị returned sau khi thực hiện | Liên kết reversal, khôi phục nghĩa vụ phù hợp |
| **BANK-T08** | Receipt không xác định được khách hàng | Đưa vào unidentified/unapplied với owner |
| **BANK-T09** | Một receipt thanh toán nhiều hóa đơn | Allocation đúng và còn lại được theo dõi |
| **BANK-T10** | Bank fee/interest chưa có bút toán | Tạo journal theo mapping và match sao kê |
| **BANK-T11** | Transfer A→B khác ngày ghi có | Theo dõi in-transit, không tính trùng tiền |
| **BANK-T12** | Statement file gửi lại | Nhận diện statement/transaction duplicate |
| **BANK-T13** | Số dư GL và adjusted statement lệch | Tạo exception, không tự force match |
| **BANK-T14** | Nạp lại migration batch | Không ghi trùng opening balance/open items |
| **BANK-T15** | User không có quyền duyệt payment | Bị từ chối và audit được lưu |
| **BANK-T16** | Tài khoản ngoại tệ có open items | Giữ original amount, currency, rate và carrying amount |

### 23.1. Tiêu chí nghiệm thu

- Bank account master và GL mapping được Finance/Treasury phê duyệt.
- Opening GL balance khớp số liệu đã chốt theo ledger, pháp nhân và currency.
- Bank statement opening/closing balance và sequence được kiểm tra.
- Outstanding payments, deposits in transit, transfers và receipts chưa phân bổ có register đầy đủ.
- Mọi payment unknown outcome có trạng thái tra cứu và owner.
- Không có giao dịch bị ghi nhận hai lần khi import statement hoặc rerun migration.
- Phí, lãi, return và reversal được hạch toán theo policy.
- Bank reconciliation report khớp hoặc mọi exception có owner, hạn xử lý và phê duyệt.
- Quyền maker-checker và audit trail được kiểm thử.
- Runbook import statement, match, exception và escalation được bàn giao.

## 24. Hypercare và vận hành sau cutover

Trong những ngày đầu vận hành, theo dõi:

- Số dư GL so với sao kê đầu tiên.
- Statement import success, duplicate và missing sequence.
- Payment pending/unknown outcome và payment return.
- Deposit in transit quá hạn.
- Unidentified/unapplied receipts và tuổi khoản treo.
- Transfer in transit chưa ghi có ở tài khoản đích.
- Bank fee/interest chưa được ghi sổ.
- Reconciliation mismatch theo số lượng và giá trị.
- Lệnh thanh toán bị từ chối, quyền ngân hàng và maker-checker.

Mỗi exception cần người nhận, thời hạn, mức độ, cách điều tra và điều kiện đóng. Khoản treo giá trị lớn hoặc ảnh hưởng thanh toán lương/nhà cung cấp cần escalation theo mức độ nghiệp vụ.

### 24.1. Runbook tối thiểu

1. Kiểm tra statement ID, ngày, account và currency.
2. Xác định transaction ID và trạng thái ngân hàng.
3. Tra cứu payment/receipt/transfer trong ERP.
4. Kiểm tra duplicate và các tham chiếu đã match.
5. Xác định lỗi dữ liệu, mapping, thời gian hay ngân hàng.
6. Gán owner và thực hiện điều chỉnh theo phê duyệt.
7. Chạy lại matching/đối soát.
8. Lưu evidence và đóng exception.

Không dùng quyền quản trị để sửa trực tiếp số dư hoặc xóa dòng sao kê đã import nhằm giải quyết nhanh một chênh lệch.

## 25. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ chuyển số dư GL tổng | Mất chi tiết giao dịch đang đi đường | Chuyển open item register và cross-reference |
| Chuyển số dư GL cùng chi tiết nhưng không loại trừ bút toán | Ghi nhận tiền hai lần | Thiết kế rõ opening GL và open item accounting |
| Coi available balance là GL balance | Sai số dư đầu kỳ | Dùng nguồn và thời điểm đúng |
| Coi timeout là payment thất bại | Gửi lệnh trùng | Tra cứu trạng thái ngân hàng trước replay |
| Coi bank accepted là đã settled | Đóng công nợ quá sớm | Phân biệt received, processing và executed |
| Ghi giảm AR khi chưa xác định người trả | Phân bổ sai khách/hóa đơn | Unidentified/unapplied workflow |
| Bỏ qua deposit in transit | Ghi nhận thu hai lần khi sao kê về | Match với khoản đã ghi sổ |
| Không theo dõi transfer in transit | Số dư hai tài khoản lệch không giải thích | Transfer ID và clearing account |
| Hạch toán mọi dòng chưa match vào một tài khoản phí | Sai phân loại doanh thu/chi phí/công nợ | Phân loại statement code và xác minh |
| Chỉ đối chiếu tổng số dư | Giao dịch sai có thể bù trừ nhau | Match transaction-level và control total |
| Không giữ statement ID/sequence | Không phát hiện sao kê thiếu/trùng | Statement import control |
| Không xử lý payment return/reversal | Công nợ và tiền sai trạng thái | Liên kết giao dịch gốc và reversal |
| Không khóa quyền legacy sau cutover | Hai hệ thống cùng phát lệnh/ghi nhận | Chuyển ownership và thu hồi quyền |
| Không có owner cho suspense | Khoản treo tồn tại vô thời hạn | Aging report, SLA và escalation |

## 26. Checklist phê duyệt số dư tiền và open items

- [ ] Phạm vi pháp nhân, ledger, bank account, currency và quỹ tiền mặt đã được xác định.
- [ ] Bank account master có owner, trạng thái, GL mapping và quyền truy cập.
- [ ] Cutoff date/time, timezone, posting date và value date được thống nhất.
- [ ] GL/cashbook balance và bank statement balance có nguồn và bằng chứng.
- [ ] Adjusted bank balance và adjusted book balance đã được tính, giải thích và ký duyệt.
- [ ] Deposit in transit có deposit ID, số tiền, chứng từ nguồn và ngày dự kiến clear.
- [ ] Outstanding payment có instruction/end-to-end ID và trạng thái ngân hàng.
- [ ] Payment timeout/unknown outcome đã được tra cứu trước khi quyết định gửi lại.
- [ ] Receipt unidentified/unapplied có owner, aging và quy trình phân bổ.
- [ ] Transfer in transit có transfer ID và tham chiếu tài khoản nguồn/đích.
- [ ] Bank fee, interest, return, reversal và chargeback được phân loại/hạch toán đúng.
- [ ] Opening GL và open items không tạo bút toán trùng.
- [ ] Statement import có statement ID/sequence, count và control balance.
- [ ] Matching hỗ trợ giao dịch một-nhiều/nhiều-một và có kiểm soát manual match.
- [ ] Ngoại tệ giữ original amount, currency, rate và carrying amount.
- [ ] Maker-checker, quyền beneficiary, service account và audit trail được kiểm thử.
- [ ] Reconciliation exception có ID, owner, severity, due date và evidence.
- [ ] SIT/UAT bao phủ pending, rejected, returned, duplicate, timeout và transfer.
- [ ] Final reconciliation và sign-off được hoàn tất trước go-live.
- [ ] Runbook, dashboard, hypercare owner và escalation path đã sẵn sàng.

**Kết quả mong đợi:** Dữ liệu tiền chuyển kỳ đáng tin cậy khi số dư GL được đối chiếu với sao kê tại cùng mốc, mọi khoản chênh lệch có bản chất và trạng thái rõ, các giao dịch chưa tất toán được chuyển cùng khóa tham chiếu và không phát sinh hiệu ứng ghi nhận lặp. Khi bank account master, opening balance, open item register, statement matching và kiểm soát quyền được thống nhất, doanh nghiệp có thể tiếp tục thu/chi trên ERP mới mà vẫn truy vết được dòng tiền từ chứng từ đến ngân hàng và sổ cái.
