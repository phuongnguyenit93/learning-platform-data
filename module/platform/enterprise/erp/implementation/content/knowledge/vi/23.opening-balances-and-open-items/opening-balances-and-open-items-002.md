# Công nợ phải thu, phải trả và tuổi nợ theo đối tượng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt số dư đầu kỳ trên sổ cái với các khoản phải thu, phải trả còn mở ở cấp đối tác và chứng từ.
2. Xác định phạm vi dữ liệu công nợ cần chuyển tại thời điểm chốt, bao gồm số tiền còn phải thu/trả, hạn thanh toán, tiền tệ, pháp nhân, tài khoản đối chiếu và trạng thái xử lý.
3. Thiết kế mapping chính xác từ mã khách hàng/nhà cung cấp nguồn sang Business Partner và tài khoản công nợ đích, bảo toàn khóa nguồn và không làm mất phân biệt giữa các đối tượng.
4. Tính tuổi nợ theo ngày chốt và hạn thanh toán, phân nhóm chưa đến hạn/quá hạn, đồng thời nhận diện dữ liệu thiếu không đủ cơ sở phân loại.
5. Kiểm soát thanh toán một phần, bù trừ, ghi có, tranh chấp, giữ thanh toán và các khoản mở có liên quan.
6. Đối chiếu công nợ theo từng đối tác, từng chứng từ, tài khoản đối chiếu và tổng sổ cái để phát hiện lỗi mà tổng số có thể che khuất.
7. Tổ chức diễn tập nạp số dư và khoản mở, xử lý lỗi mapping, chạy lại an toàn, kiểm tra trường bắt buộc và đưa ra quyết định tiếp tục hoặc hoãn chuyển đổi.
8. Lập bằng chứng bàn giao có xác nhận của tài chính, kho, vận hành và ban chỉ đạo.

Bài thuộc chương **Dữ liệu chuyển kỳ** của **ERP_IMPLEMENTATION**. Trong dự án triển khai ERP, việc di chuyển dữ liệu phải bảo đảm số dư và nghĩa vụ đang tồn tại được phản ánh đúng ở hệ thống mới. Công nợ phải thu (Accounts Receivable – AR) và phải trả (Accounts Payable – AP) cần được chuyển ở cấp đối tác và khoản mở để doanh nghiệp tiếp tục thu tiền, thanh toán, đối chiếu và theo dõi tuổi nợ. Nếu chỉ chuyển tổng số dư sổ cái mà không giữ chứng từ, hạn thanh toán và đối tác, doanh nghiệp có thể cân được bảng cân đối nhưng không biết ai đang nợ, khoản nào quá hạn hoặc hóa đơn nào cần xử lý.

## 1. Số dư đầu kỳ và khoản công nợ còn mở

Khi chuyển hệ thống, cần phân biệt hai lớp dữ liệu:

- **Số dư sổ cái (General Ledger opening balance):** tổng giá trị theo tài khoản, pháp nhân, kỳ và các chiều phân tích.
- **Khoản mở công nợ (Open item):** từng hóa đơn, khoản phải thu/phải trả, khoản thanh toán chưa phân bổ hoặc chứng từ còn nghĩa vụ, gắn với một khách hàng/nhà cung cấp cụ thể.

Ví dụ, tổng phải thu là 130 triệu đồng. Số dư này có thể gồm hai khoản:

- Khách hàng A còn nợ 80 triệu đồng.
- Khách hàng B còn nợ 50 triệu đồng.

Nếu chỉ nạp số dư 130 triệu vào tài khoản phải thu mà không nạp hai khoản mở, báo cáo tổng thể vẫn có thể cân nhưng bộ phận thu hồi nợ không có dữ liệu để biết 80 triệu thuộc khách A hay 50 triệu thuộc khách B, hóa đơn nào quá hạn và khoản nào đã được thanh toán một phần.

Ngược lại, nếu nạp hai khoản mở mà hệ thống tự động ghi tăng tài khoản đối chiếu phải thu, rồi tiếp tục nạp thêm số dư tổng 130 triệu vào chính tài khoản đó, công nợ có thể bị ghi nhận thành 260 triệu. Vì vậy, cần chọn rõ một cơ chế:

1. Nạp khoản mở tạo số dư tài khoản đối chiếu; khi đó không nạp thêm tổng số dư tương ứng lần nữa.
2. Nạp khoản mở chỉ để theo dõi chi tiết, còn số dư GL được nạp riêng; khi đó phải xác nhận cơ chế tích hợp và bảo đảm hai lớp không tự ghi trùng.

Cách triển khai phụ thuộc ERP và cấu hình subledger/GL. Điều kiện bắt buộc là tổng khoản mở theo đối tác phải khớp tài khoản đối chiếu tương ứng, không thiếu và không ghi hai lần.

### 1.1. Công nợ phải thu (AR)

AR là khoản khách hàng còn phải trả doanh nghiệp. Dữ liệu chuyển đổi thường cần:

- Mã khách hàng nguồn và Business Partner đích.
- Pháp nhân, đơn vị bán hàng hoặc tổ chức chịu trách nhiệm.
- Số hóa đơn/chứng từ gốc và tham chiếu hệ thống cũ.
- Ngày chứng từ, ngày ghi nhận và ngày đến hạn.
- Tổng giá trị ban đầu, số đã thu, số còn mở.
- Tiền tệ giao dịch và tiền tệ hạch toán.
- Điều khoản thanh toán, phương thức và điều kiện chiết khấu nếu áp dụng.
- Tài khoản đối chiếu phải thu và các chiều phân tích.
- Trạng thái tranh chấp, giữ thu, thu hồi nợ hoặc bù trừ.
- Thông tin thanh toán chưa phân bổ nếu nằm trong phạm vi.

Mỗi khoản mở cần truy được về đối tác và chứng từ nguồn. Không nên chỉ nạp tổng dư nợ theo khách hàng nếu doanh nghiệp cần tiếp tục theo dõi hạn thanh toán và đối chiếu từng hóa đơn.

### 1.2. Công nợ phải trả (AP)

AP là khoản doanh nghiệp còn phải thanh toán cho nhà cung cấp. Dữ liệu thường cần:

- Mã nhà cung cấp nguồn và Business Partner đích.
- Pháp nhân mua hàng và đơn vị chịu trách nhiệm.
- Số hóa đơn nhà cung cấp và tham chiếu chứng từ nguồn.
- Ngày hóa đơn, ngày ghi nhận, ngày đến hạn.
- Tổng giá trị, số đã thanh toán, số còn phải trả.
- Tiền tệ, tỷ giá và tài khoản đối chiếu phải trả.
- Điều khoản thanh toán, chiết khấu thanh toán và phương thức.
- Trạng thái giữ thanh toán, tranh chấp, khấu trừ hoặc bù trừ.
- Liên kết với đơn mua, phiếu nhận và chứng từ điều chỉnh khi có.

Không suy ra một khoản đã đến hạn chỉ từ việc nó chưa thanh toán. Phải có ngày đến hạn hoặc quy tắc tính hạn từ điều khoản thanh toán và ngày gốc đã được xác nhận.

## 2. Thời điểm chốt và nguyên tắc chuyển khoản mở

Khoản mở phải được xác định tại một thời điểm chốt (cut-off). Thời điểm này xác định giao dịch nào thuộc hệ thống cũ, giao dịch nào thuộc hệ thống mới và cách xử lý giao dịch phát sinh trong cửa sổ chuyển đổi.

Một hồ sơ chốt cần ghi:

- Ngày và giờ chốt, kèm múi giờ.
- Hệ thống nguồn và trạng thái freeze giao dịch.
- Pháp nhân, tài khoản, khách hàng/nhà cung cấp và phạm vi chứng từ.
- Các khoản đã ghi nhận trước cut-off nhưng chưa thanh toán/thu tiền.
- Thanh toán, credit note, debit note, bù trừ và điều chỉnh đang chờ.
- Giao dịch phát sinh sau cut-off và cơ chế ghi nhận ở hệ thống được chọn.
- Snapshot nguồn, người trích xuất và tổng kiểm soát.
- Các ngoại lệ đã được chủ nghiệp vụ phê duyệt.

Trong bài diễn tập CD-09, thời điểm chốt là **20:00 ngày 30/09/2026 theo giờ Việt Nam**. Mọi số dư và khoản mở trong ảnh chốt phải phản ánh trạng thái tại thời điểm đó. Giao dịch thử thu tiền phát sinh sau khi nạp R2 hoặc đơn ngoại tuyến phát sinh lúc 21:55 không được cộng ngược vào ảnh số dư 20:00.

### 2.1. Phân biệt ngày chứng từ, ngày ghi sổ và ngày đến hạn

Ba ngày có ý nghĩa khác nhau:

- **Document date:** ngày thể hiện trên hóa đơn/chứng từ.
- **Posting date:** ngày nghiệp vụ được ghi vào sổ kế toán.
- **Due date:** ngày khoản tiền đến hạn theo điều khoản thanh toán.

Tuổi nợ thường được tính từ ngày chốt so với ngày đến hạn, nhưng doanh nghiệp phải xác nhận chính sách báo cáo. Nếu dùng ngày hóa đơn thay cho ngày đến hạn, đó là một chỉ số tuổi chứng từ khác. Không tráo hai cách tính mà không đổi tên chỉ số.

Nếu dữ liệu nguồn có timestamp, cần chuyển sang ngày nghiệp vụ theo múi giờ đã thống nhất trước khi tính. Trong CD-09 dùng giờ Việt Nam và thời điểm chốt 20:00 ngày 30/09/2026; không diễn giải ngày chốt theo UTC.

### 2.2. Đóng băng và giao dịch phát sinh trong cửa sổ cutover

Trước khi trích xuất cuối:

1. Thông báo thời điểm freeze cho các bộ phận.
2. Dừng hoặc kiểm soát tác vụ tự động có thể tạo chứng từ mới.
3. Chụp số dư và danh sách khoản mở tại thời điểm chốt.
4. Ghi nhận các giao dịch đang xử lý dở.
5. Quy định hệ thống nào được phép nhận giao dịch trong thời gian chuyển đổi.
6. Ghi sổ ngoại tuyến vào một danh sách có owner và khóa duy nhất.
7. Sau khi mở hệ thống, nhập giao dịch phát sinh đúng một lần vào hệ thống được chọn và đối soát.

Không đưa giao dịch sau cut-off vào snapshot mở đầu kỳ. Nếu đưa vào cả nguồn lẫn đích, có nguy cơ ghi nhận hai lần; nếu bỏ qua hoàn toàn, có thể mất giao dịch.

## 3. Tuổi nợ theo đối tác và chứng từ

Tuổi nợ (aging) giúp phân loại khoản mở theo thời gian còn lại đến hạn hoặc số ngày đã quá hạn. Báo cáo phải cho biết khoản nợ thuộc đối tác nào, chứng từ nào và đang ở nhóm nào.

### 3.1. Công thức tính theo ngày đến hạn

Với ngày chốt là ngày cần lập báo cáo:

\[
OverdueDays=\max(0,\ CutoffDate-DueDate)
\]

Nếu DueDate sau CutoffDate, khoản chưa đến hạn. Nếu DueDate trước CutoffDate, số ngày quá hạn là chênh lệch ngày lịch theo chính sách đã thống nhất.

Có thể phân nhóm tham khảo:

| Nhóm tuổi nợ | Điều kiện |
|---|---|
| Chưa đến hạn (Current/Not Due) | Due date lớn hơn hoặc bằng ngày chốt, theo quy ước doanh nghiệp |
| Quá hạn 1–30 ngày | OverdueDays từ 1 đến 30 |
| Quá hạn 31–60 ngày | OverdueDays từ 31 đến 60 |
| Quá hạn 61–90 ngày | OverdueDays từ 61 đến 90 |
| Quá hạn trên 90 ngày | OverdueDays lớn hơn 90 |
| Chưa xác định | Thiếu hoặc không hợp lệ ngày đến hạn/điều khoản cần thiết |

Các bucket có thể được doanh nghiệp điều chỉnh. Phải định nghĩa ranh giới nhất quán và ghi rõ khoản đến hạn đúng ngày chốt thuộc nhóm nào. Ví dụ trong bài này, nếu due date bằng ngày chốt thì coi là chưa quá hạn; quá hạn bắt đầu từ ngày tiếp theo.

### 3.2. Tính theo đối tác nhưng giữ chi tiết chứng từ

Báo cáo có thể tổng hợp theo khách hàng/nhà cung cấp, nhưng phải drill-down được tới từng khoản mở. Ví dụ:

| Đối tác | Chứng từ | Còn mở (triệu VND) | Due date | Ngày chốt | Nhóm |
|---|---|---:|---|---|---|
| BP-A | AR-01 | 80 | 25/09/2026 | 30/09/2026 | Quá hạn 1–30 ngày |
| BP-B | AR-02 | 50 | 12/10/2026 | 30/09/2026 | Chưa đến hạn |
| BP-C | AP-01 | 70 | Chưa có | 30/09/2026 | Chưa xác định |

Từ dữ liệu CD-09:

- AR-01 của BP-A: ngày đến hạn 25/09/2026; tại 30/09/2026 đã quá hạn **5 ngày**, thuộc nhóm 1–30 ngày.
- AR-02 của BP-B: ngày đến hạn 12/10/2026; tại 30/09/2026 còn **12 ngày** đến hạn, thuộc nhóm chưa đến hạn.
- AP-01 của BP-C: chưa thanh toán 70 triệu, nhưng dữ liệu tình huống không cung cấp ngày đến hạn. Không thể kết luận khoản này quá hạn hay chưa đến hạn; phải xác minh ngày đến hạn hoặc điều khoản thanh toán trước khi đưa vào bucket tuổi nợ.

Không lấy trung bình tuổi nợ của đối tác để thay cho chi tiết khoản mở. Một khách hàng có thể có một hóa đơn quá hạn 60 ngày và một hóa đơn mới chưa đến hạn; tổng dư nợ không thể hiện đầy đủ rủi ro thu hồi.

### 3.3. Không bù trừ AR và AP tùy tiện

Một đối tác có thể vừa là khách hàng vừa là nhà cung cấp. Tuy nhiên, phải thu và phải trả là các nghĩa vụ khác nhau. Không tự lấy AP trừ AR hoặc gộp hai số dư để báo cáo một số thuần nếu chưa có cơ sở hợp đồng, pháp lý, kế toán và phê duyệt bù trừ.

Trong ERP, cùng một Business Partner có thể có vai trò customer và supplier, nhưng open items, tài khoản đối chiếu, kỳ, tiền tệ và quyền xử lý vẫn phải tách đúng. Nếu doanh nghiệp có thỏa thuận bù trừ, phải nạp thông tin liên kết và chứng từ bù trừ theo chính sách.

## 4. Thiết kế dữ liệu khoản mở

Một record open item tối thiểu nên có các trường:

| Trường | Ý nghĩa | Kiểm soát |
|---|---|---|
| Source system | Hệ thống nguồn | Ghi rõ hệ thống phát sinh |
| Source key | Khóa khoản mở nguồn | Không mất tiền tố/định danh; duy nhất trong phạm vi nguồn |
| Target BP | Business Partner đích | Ánh xạ đúng khách hàng/nhà cung cấp |
| Company code/legal entity | Pháp nhân | Thuộc đúng đơn vị kế toán |
| Document reference | Số chứng từ nguồn | Tra cứu và đối chiếu được |
| Document type | Loại khoản mở | AR invoice, AP invoice, credit memo, payment on account… |
| Document date | Ngày chứng từ | Đúng định dạng và ý nghĩa |
| Posting date | Ngày ghi nhận | Thuộc kỳ hợp lệ |
| Due date | Ngày đến hạn | Có giá trị hoặc trạng thái chưa xác định rõ |
| Original amount | Giá trị ban đầu | Đúng tiền tệ và dấu |
| Paid/cleared amount | Đã thu/đã trả/đã bù trừ | Có tham chiếu thanh toán |
| Open amount | Số còn mở | Tính lại được từ giá trị và thanh toán |
| Transaction currency | Tiền tệ giao dịch | Mã tiền tệ hợp lệ |
| Local currency amount | Giá trị tiền tệ hạch toán | Tỷ giá và ngày tỷ giá đúng |
| Reconciliation account | Tài khoản đối chiếu | Đúng tài khoản AR/AP |
| Payment terms/method | Điều khoản/phương thức | Dùng để kiểm tra due date |
| Dispute/payment block | Tranh chấp/giữ thanh toán | Có lý do và owner |
| Source reference/lineage | Truy vết nguồn | Liên kết snapshot, batch và mapping version |

Không phải mọi trường đều bắt buộc trong mọi ERP, nhưng các trường cần thiết để tái hiện số dư, tính tuổi nợ và đối soát phải có hoặc có nguồn thay thế được phê duyệt.

### 4.1. Số tiền ban đầu và số tiền còn mở

Với khoản phải thu đơn giản:

\[
OpenAmount=OriginalAmount-Receipts-CreditMemos-ApprovedOffsets
\]

Với khoản phải trả:

\[
OpenAmount=OriginalAmount-Payments-CreditMemos-ApprovedOffsets
\]

Công thức thực tế còn phụ thuộc dấu kế toán, tiền tệ, chênh lệch tỷ giá, phí, thuế, điều chỉnh và cách ERP biểu diễn khoản ghi có. Không chỉ lấy số dư hiện tại rồi bỏ mất lịch sử đã thanh toán nếu doanh nghiệp cần đối chiếu từng chứng từ.

Nếu một hóa đơn đã thu một phần, cần nạp đúng số còn mở và trạng thái thanh toán một phần, hoặc nạp các khoản thanh toán/clearing tương ứng theo thiết kế. Không vừa giảm open amount vừa nạp thêm khoản thanh toán đã được phản ánh trong số dư nếu không có quy tắc rõ.

### 4.2. Thanh toán chưa phân bổ và khoản ghi có

Một khoản tiền khách hàng đã trả nhưng chưa phân bổ vào hóa đơn không nên tự gán cho một invoice chỉ để làm báo cáo tuổi nợ khớp. Cần giữ là payment on account/unapplied cash hoặc loại chứng từ tương ứng, có đối tác, ngày, tiền tệ và tham chiếu.

Tương tự, credit memo hoặc khoản ghi có nhà cung cấp cần được xử lý theo đúng quan hệ và quy tắc bù trừ. Một khoản ghi có có thể giảm nghĩa vụ phải trả nhưng không nhất thiết được phân bổ tự động vào hóa đơn cụ thể nếu chưa được xác nhận.

## 5. Mapping mã khách hàng/nhà cung cấp sang Business Partner

Trong nhiều ERP hiện đại, khách hàng và nhà cung cấp có thể được quản lý dưới mô hình Business Partner (BP), với các role và dữ liệu tổ chức khác nhau. Mapping phải bảo toàn danh tính và vai trò của từng đối tượng.

### 5.1. Không chuẩn hóa mất tính duy nhất

Mã nguồn có thể gồm tiền tố, hậu tố, số 0 đầu hoặc phân biệt theo hệ thống/pháp nhân. Nếu chuẩn hóa quá mức, hai đối tượng khác nhau có thể bị gộp.

Ví dụ trong CD-09:

- AR-01 phải ánh xạ tới BP-A.
- AR-02 phải ánh xạ tới BP-B.
- AR-01 thuộc khách A-09.
- AR-02 thuộc khách B-09.

Ở lượt R1, bước chuẩn hóa sai rút A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ bị ghép nhầm hai khoản phải thu. Đây là lỗi mất thông tin định danh: phần tiền vẫn tồn tại nhưng thuộc sai khách hàng.

### 5.2. Crosswalk phải có khóa đủ phạm vi

Một crosswalk nên có:

| Trường | Mục đích |
|---|---|
| Source system | Phân biệt mã từ các hệ thống khác nhau |
| Source entity | Customer/Supplier hoặc loại đối tượng |
| Source legal entity | Pháp nhân nguồn khi mã chỉ duy nhất trong từng công ty |
| Source key nguyên gốc | Giữ nguyên mã đầy đủ như A-09, B-09 |
| Target BP ID | BP-A, BP-B hoặc mã đích tương ứng |
| BP role | Customer, Supplier hoặc cả hai theo phê duyệt |
| Effective date | Thời điểm mapping có hiệu lực |
| Mapping version | Phiên bản bảng ánh xạ |
| Validation status | Đã xác minh, chờ xác minh, bị từ chối |
| Owner/approver | Người xác nhận và phê duyệt |

Khóa đối chiếu nên bao gồm source system + entity + legal entity (nếu cần) + source key nguyên gốc. Không chỉ dùng hậu tố số hoặc một phần mã nếu phần đó không duy nhất.

### 5.3. Kiểm tra mapping đối tác

- Mỗi source key có đúng một target BP trong phạm vi cần thiết.
- Không có hai source key khác nhau bị gộp vào một BP nếu không có quyết định master data.
- Không có một source key bị ánh xạ tới hai BP trong cùng thời điểm hiệu lực.
- Vai trò customer/supplier được gán đúng.
- Pháp nhân và tổ chức bán/mua phù hợp.
- Trạng thái BP cho phép giao dịch hoặc được xử lý ngoại lệ.
- Địa chỉ, tiền tệ, điều khoản thanh toán và tài khoản đối chiếu đúng.
- Các khoản mở giữ nguyên liên kết với chứng từ và BP sau nạp.

Nếu một đối tác bị từ chối do thiếu trường bắt buộc, các khoản mở phụ thuộc phải được giữ ở trạng thái chờ/blocked; không tự tạo BP tạm hoặc gán sang đối tác gần giống.

## 6. Xác định khoản nào còn mở tại cut-off

Không phải mọi chứng từ trong hệ thống cũ đều phải chuyển như khoản mở. Cần phân biệt:

- Hóa đơn chưa thanh toán hoặc thanh toán một phần.
- Hóa đơn đã thanh toán/đã clearing hoàn toàn.
- Thanh toán chưa phân bổ.
- Credit memo/debit memo chưa bù trừ.
- Khoản tranh chấp hoặc bị giữ.
- Khoản đã hủy/đảo.
- Khoản đang chờ ghi sổ hoặc đang chờ xác nhận.
- Khoản phát sinh sau thời điểm chốt.

Một chứng từ đã đóng không nên được nạp lại như khoản mở. Một chứng từ đã thanh toán một phần phải giữ đúng số còn lại và quan hệ thanh toán. Nếu giao dịch thanh toán đang trên đường xử lý tại thời điểm chốt, cần xác định nó đã được ghi nhận ở nguồn hay chưa và xử lý nhất quán.

### 6.1. Trạng thái và quyết định chuyển

| Trạng thái nguồn | Cách xử lý tham khảo |
|---|---|
| Open/unpaid | Nạp khoản mở với số dư còn lại và due date |
| Partially paid | Nạp open amount hoặc lịch sử clearing theo thiết kế |
| Fully paid/cleared | Không nạp thành open item; giữ lịch sử nếu thuộc scope |
| Credit memo open | Nạp khoản ghi có và trạng thái chưa phân bổ/bù trừ |
| Disputed | Nạp khoản mở kèm dispute flag/reason và owner |
| Payment blocked | Giữ trạng thái block và lý do; không tự giải phóng |
| Cancelled/reversed | Không tạo nghĩa vụ mở giả; giữ tham chiếu audit nếu cần |
| Unknown/ambiguous | Quarantine hoặc chờ owner xác nhận |

### 6.2. Cut-off và thanh toán đang xử lý

Cần xác định rõ một giao dịch thanh toán được coi là đã hoàn tất tại thời điểm nào: lúc tạo lệnh, lúc ngân hàng chấp nhận, lúc sao kê xác nhận hay lúc hạch toán. Không mặc định lệnh đã tạo là tiền đã rời tài khoản.

Đối với các khoản thu/chi trong ngày cut-off, cần đối chiếu trạng thái ngân hàng, clearing và sổ kế toán theo chính sách. Nếu thanh toán sau 20:00 ngày 30/09, không tự đưa vào snapshot 20:00 trừ khi nguồn chốt đã ghi nhận và có quy tắc rõ.

## 7. Quy trình tính tuổi nợ và kiểm tra ngày đến hạn

### 7.1. Xác định nguồn của due date

Due date có thể được lưu trực tiếp trên chứng từ hoặc tính từ:

- Ngày hóa đơn.
- Điều khoản thanh toán, ví dụ Net 30.
- Lịch thanh toán theo kỳ.
- Ngày nhận hàng/biên bản nghiệm thu nếu hợp đồng quy định.
- Ngày bắt đầu tính hạn sau khi nhận đủ chứng từ.

Nếu tính từ payment terms, phải xác nhận ngày gốc, lịch ngày làm việc, ngày nghỉ, quy tắc cuối tháng và cách làm tròn. Không tự lấy ngày hóa đơn + 30 ngày nếu hợp đồng dùng ngày cuối tháng hoặc ngày làm việc.

### 7.2. Kiểm tra tuổi nợ

Với từng khoản:

1. Xác định số tiền còn mở tại cut-off.
2. Xác định due date hợp lệ.
3. So due date với cutoff date.
4. Tính số ngày quá hạn hoặc số ngày còn lại.
5. Gán bucket theo policy.
6. Giữ nguyên đối tác, chứng từ, currency và trạng thái.
7. Đưa khoản thiếu due date hoặc tranh chấp đặc biệt vào nhóm riêng.

Nếu khoản có nhiều lịch thanh toán hoặc nhiều installment, cần tách thành các dòng có due date riêng; không gán một ngày đến hạn duy nhất cho toàn bộ khoản nếu thực tế nghĩa vụ được chia kỳ.

### 7.3. Tuổi nợ theo số tiền còn mở

Giả sử một hóa đơn ban đầu 100 triệu, đã thu 40 triệu trước cut-off, còn 60 triệu. Nếu toàn bộ 60 triệu còn lại có cùng due date, báo cáo aging tính trên 60 triệu. Nếu thanh toán được phân bổ cho các installment khác nhau, cần tính từng phần theo due date tương ứng.

Không tính aging trên original amount khi phần lớn đã được thu/trả, trừ khi báo cáo được đặt tên rõ là phân tích giá trị hóa đơn gốc. Báo cáo quản trị thu hồi nợ thường cần open amount thực tế.

## 8. Đối soát AR/AP với sổ cái

Đối soát cần được thực hiện ở nhiều cấp. Tổng GL cân không chứng minh từng đối tác đúng.

### 8.1. Đối soát tổng

- Tổng AR open items theo pháp nhân và tiền tệ.
- Tổng AP open items theo pháp nhân và tiền tệ.
- Số dư tài khoản đối chiếu AR/AP trên GL.
- Chênh lệch giữa subledger và GL.
- Các khoản thanh toán chưa phân bổ và credit memo.
- Các khoản ngoại lệ được phê duyệt.

### 8.2. Đối soát theo đối tác và chứng từ

Mỗi khoản cần so:

- Source key.
- Target BP.
- Số chứng từ.
- Original amount.
- Open amount.
- Currency.
- Due date.
- Document status.
- Reconciliation account.
- Pháp nhân.
- Tham chiếu thanh toán/clearing.

Một lỗi hoán đổi hai đối tác có thể giữ nguyên tổng AR và làm GL cân, nhưng báo cáo tuổi nợ theo khách hàng bị sai. Vì vậy, kiểm tra phải so theo khóa và từng đối tác, không chỉ tổng.

### 8.3. Đối soát số dư đầu kỳ CD-09

Bộ số của công ty CT09 tính bằng **triệu đồng**:

| Khoản mục | Giá trị | Diễn giải |
|---|---:|---|
| AR-01 → BP-A | 80 | Khách A-09, hạn 25/09, quá hạn tại 30/09 |
| AR-02 → BP-B | 50 | Khách B-09, hạn 12/10, chưa đến hạn tại 30/09 |
| AP-01 → BP-C | 70 | Chưa thanh toán; chưa có due date trong dữ kiện |
| ST-01 → PL1/K01/M01/L01 | 60 | Tồn kho: 100 chiếc × 600.000 đồng |
| FA-01 → TS-01 | 90 | Giá trị còn lại; nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 → NH-01 | 40 | Số dư tiền gửi đã đối chiếu sao kê |

Bảng cân đối thử có:

| Bên Nợ | Triệu VND | Bên Có | Triệu VND |
|---|---:|---|---:|
| Phải thu | 130 | Hao mòn lũy kế | 30 |
| Tồn kho | 60 | Phải trả | 70 |
| Nguyên giá tài sản | 120 | Vốn | 250 |
| Tiền gửi | 40 |  |  |
| **Tổng Nợ** | **350** | **Tổng Có** | **350** |

Giá trị còn lại của tài sản là 90 triệu = nguyên giá 120 triệu trừ hao mòn lũy kế 30 triệu. Trong bảng cân đối thử, ghi nguyên giá bên Nợ 120 và hao mòn lũy kế bên Có 30; không ghi thêm 90 vào sổ cái vì sẽ cộng trùng tài sản.

Tương tự, nếu nạp các khoản mở AR 80 + 50 và AP 70 làm phát sinh số dư tài khoản đối chiếu, không nạp thêm số dư tổng AR 130 và AP 70 vào cùng tài khoản. Nếu kiến trúc migration tách nạp subledger và GL, phải xác nhận cách ghi nhận để mỗi số dư chỉ xuất hiện một lần.

### 8.4. Đối soát theo chiều nghiệp vụ

Đối với tồn kho, không chỉ kiểm tra tổng 60 triệu. Cần đối chiếu theo pháp nhân, kho, mã hàng, vị trí, UOM và trạng thái tồn. Với tài sản, kiểm tra nguyên giá, hao mòn, ngày đưa vào sử dụng, mã tài sản và giá trị còn lại. Với tiền gửi, kiểm tra tài khoản NH-01 và số dư đã đối chiếu sao kê.

Đối với AR/AP, đối chiếu theo BP, chứng từ và due date. Một khoản quá hạn bị gán sang khách khác là lỗi trọng yếu dù tổng AR 130 triệu vẫn đúng.

## 9. Diễn tập lỗi mapping R1 và chạy lại R2

### 9.1. Lỗi R1 cần tái hiện

Trong lượt R1, bước chuẩn hóa sai đã rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ sau đó bị ghép nhầm:

- AR-01 đáng lẽ thuộc BP-A nhưng lại nạp sang BP-B.
- AR-02 đáng lẽ thuộc BP-B nhưng lại nạp sang BP-A.

Kết quả:

| Đối tác đích | Số đúng theo nguồn | Số thực tế R1 | Chênh lệch đích trừ nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| **Tổng AR** | **130** | **130** | **0** |

R1 vẫn có hai khoản phải thu, tổng 130 triệu và sổ cái cân. Tuy nhiên, khoản quá hạn 80 triệu của khách A-09 đang bị gán cho BP-B; khoản chưa đến hạn 50 triệu của khách B-09 lại bị gán cho BP-A. Dữ liệu theo đối tác, báo cáo tuổi nợ và trách nhiệm thu hồi đều sai.

Đây là lý do không thể chỉ dùng tổng GL hoặc tổng AR làm bằng chứng nghiệm thu. Phải kiểm tra source key → target BP ở từng khoản.

### 9.2. Xử lý R1 trước R2

Phải giữ nguyên nhật ký R1, không ghi đè lịch sử lỗi. Trong môi trường thử có thể đặt lại:

1. Lưu snapshot nguồn, mapping version, batch/run ID và kết quả R1.
2. Đánh dấu AR-01 và AR-02 là các dòng sai đối tác.
3. Xác nhận BP-A/BP-B và các khoản mở đang tồn tại ở đích.
4. Kiểm tra dữ liệu R1 chưa được dùng cho giao dịch thu tiền hoặc clearing.
5. Sửa crosswalk theo khóa nguồn nguyên gốc: AR-01/A-09 → BP-A; AR-02/B-09 → BP-B.
6. Dùng thủ tục reset/rollback hợp lệ của môi trường thử để loại kết quả sai; nếu không thể xóa an toàn, dùng cách đảo được phê duyệt.
7. Đối chiếu sau reset để chắc chắn không còn khoản mở sai hoặc bản ghi trùng.
8. Chạy R2 với cùng snapshot đầu vào và mapping version đã sửa.
9. Đối chiếu từng khóa nguồn, BP, chứng từ, due date và số tiền trước khi ký.

Không nạp chồng hai khoản mới lên hai khoản R1. Nếu chỉ chạy insert lần nữa, có thể tạo bốn khoản mở hoặc làm số dư tăng gấp đôi.

### 9.3. Tiêu chí R2

R2 chỉ được coi là đúng khi:

- AR-01 xuất hiện đúng một lần và thuộc BP-A.
- AR-02 xuất hiện đúng một lần và thuộc BP-B.
- AR-01 có 80 triệu, due date 25/09/2026, tuổi nợ 5 ngày tại cut-off.
- AR-02 có 50 triệu, due date 12/10/2026, chưa đến hạn tại cut-off.
- Tổng AR là 130 triệu.
- Chênh lệch theo BP-A và BP-B đều bằng 0.
- Không có source key bị mất hoặc bị ánh xạ hai lần.
- Tài khoản đối chiếu AR và GL không bị ghi tăng hai lần.
- Nhật ký R1 và R2 được giữ riêng, có liên kết.

### 9.4. Nhánh thử đối tượng bị từ chối

Trong nhánh thử riêng, bỏ một trường bắt buộc của BP-B để kiểm tra:

- Đối tượng BP-B bị từ chối đúng với mã lỗi và lý do.
- AR-02 phụ thuộc BP-B không được tự động gán sang BP-A hoặc BP khác.
- Trạng thái khoản mở được đánh dấu reject/blocked/waiting dependency theo thiết kế.
- Batch không được báo hoàn tất nếu còn unresolved.
- Sau khi bổ sung trường bắt buộc và xác nhận BP-B, chỉ nạp lại phần đủ điều kiện.
- Rerun không tạo duplicate cho các khoản đã nạp đúng.

Đây là nhánh kiểm tra khả năng từ chối và thứ tự dependency, không được cộng dồn vào kết quả R2 chính.

## 10. Thử giao dịch sau R2 mà không làm sai ảnh số dư chốt

Trong bản sao sau R2, thử thu **20 triệu đồng** cho AR-01. Đây là giao dịch kiểm tra khả năng xử lý sau migration, không thuộc ảnh số dư tại thời điểm chốt 20:00 ngày 30/09/2026.

Trước thử:
- BP-A có AR-01 còn mở 80 triệu.
- BP-B có AR-02 còn mở 50 triệu.
- Tiền gửi NH-01 là 40 triệu.

Sau khi ghi nhận khoản thu 20 triệu cho AR-01 trong bản sao thử:

| Khoản | Trước thử | Giao dịch thử | Sau thử |
|---|---:|---:|---:|
| AR-01 / BP-A | 80 | Thu 20 | 60 |
| AR-02 / BP-B | 50 | Không đổi | 50 |
| Tổng AR | 130 | Giảm 20 | 110 |
| Tiền gửi NH-01 | 40 | Tăng 20 | 60 |

Kiểm tra phải xác nhận:
- Khoản thu được phân bổ đúng AR-01/BP-A.
- AR-01 còn 60 triệu, AR-02 vẫn 50 triệu.
- Tổng AR giảm từ 130 xuống 110 triệu.
- Tiền gửi tăng từ 40 lên 60 triệu.
- Không ghi nhận khoản thu hai lần khi chạy lại thao tác kiểm thử.
- Audit và chứng từ thanh toán tham chiếu đúng hóa đơn.
- Giao dịch thử được đánh dấu riêng và loại khỏi biên bản số dư mở đầu kỳ tại cut-off.

Không lấy số dư sau giao dịch thử làm số dư nguồn tại 20:00 ngày 30/09. Nếu cần chứng minh số dư mở đầu kỳ, dùng snapshot chốt và biên bản R2; nếu cần chứng minh giao dịch vận hành, dùng bản sao sau R2 và log giao dịch thử.

## 11. Kế hoạch diễn tập và quyết định theo thời gian

Diễn tập cutover phải kiểm tra cả khả năng hoàn tất và khả năng quay lui trong cửa sổ cho phép. Không thể chỉ lấy thời gian chạy migration mà bỏ thời gian xác minh và khôi phục.

### 11.1. Đồng hồ diễn tập CD-09

| Giờ Việt Nam | Mốc | Bằng chứng/đầu ra |
|---|---|---|
| 20:00–20:30 ngày 30/09/2026 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn, xác nhận bản phục hồi | Biên bản freeze, snapshot, xác nhận backup/restore |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc | Mapping version, batch log, kết quả nạp |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi | Báo cáo chênh lệch BP-A/BP-B |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút | Kế hoạch sửa, ước lượng và quyết định |
| 00:00 ngày 01/10/2026 | Hạn đưa hệ thống đã xác minh trở lại phục vụ | Go/no-go cuối |

Nếu tiếp tục theo ước lượng tại 22:10:
- Sửa và chạy R2: 40 phút, dự kiến xong 22:50.
- Kiểm chứng: 20 phút, dự kiến xong 23:10.

Thời gian khôi phục:
- Khôi phục: 45 phút.
- Xác minh: 15 phút.
- Dự phòng: 15 phút.
- Tổng cửa sổ cần giữ: **75 phút**.

Mốc quyết định cuối:

\[
00{:}00-75\text{ phút}=22{:}45
\]

Vì R2 theo ước lượng ban đầu chỉ được xác nhận lúc 23:10, đội dự án không thể chờ tới lúc đó mới quyết định quay lui mà vẫn giữ đủ cửa sổ khôi phục 75 phút. Trưởng vận hành báo không còn đủ cửa sổ dự phòng; chủ nghiệp vụ không ký số liệu R1; ban chỉ đạo quyết định hoãn và bắt đầu khôi phục **trước hoặc tại 22:45**. Không chờ tới 23:10.

Đây là quyết định dựa trên thời gian và bằng chứng: R1 sai khóa đối tác, R2 chưa thể xác minh trước hạn quyết định, chủ nghiệp vụ chưa ký, và thời gian khôi phục phải được bảo toàn.

### 11.2. Diễn tập độc lập tiếp theo

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và thử giao dịch hoàn tất trước 22:35. Chỉ được phê duyệt khi tất cả điều kiện sau được xác nhận:

- Số dư và khoản mở đối chiếu đúng.
- Phân quyền và phạm vi dữ liệu đúng.
- Kết nối với các hệ thống liên quan hoạt động.
- Khả năng phục hồi đã được xác minh.
- Nhân sự trực và người quyết định sẵn sàng.
- Nhật ký và bằng chứng đủ để truy vết.
- Không còn lỗi trọng yếu hoặc ngoại lệ chưa được chấp nhận đúng thẩm quyền.

Không lấy việc R2 chạy xong trước 22:35 làm điều kiện duy nhất. Chỉ khi dữ liệu, vận hành, bảo mật, phục hồi và nhân sự cùng sẵn sàng mới có thể ký GO.

### 11.3. Giao dịch ngoại tuyến OFF-09

Đơn ngoại tuyến OFF-09 phát sinh lúc **21:55** trong cửa sổ chuyển đổi. Giao dịch này:

- Không thuộc snapshot chốt 20:00 ngày 30/09.
- Phải được ghi nhận trong danh sách giao dịch ngoại tuyến với owner, thời điểm và khóa tham chiếu.
- Chỉ nhập **đúng một lần** vào hệ thống được chọn sau khi mở giao dịch.
- Cần kiểm tra không có bản ghi cùng khóa đã được nhập qua nguồn khác.
- Phải đối soát sau khi nhập và theo dõi trạng thái hoàn tất.

Không cộng OFF-09 vào ảnh số dư mở đầu kỳ tại 20:00. Cũng không bỏ qua giao dịch chỉ vì nó phát sinh trong lúc hệ thống đang freeze; cần quy trình xử lý ngoại tuyến rõ ràng.

## 12. Bàn giao và trách nhiệm ký xác nhận

Không một nhóm kỹ thuật nào có thể thay thế xác nhận nghiệp vụ của tất cả bộ phận. Bàn giao phải tách bằng chứng kỹ thuật, quyết định dự án và xác nhận chuyên môn.

| Vai trò | Phạm vi xác nhận |
|---|---|
| Trưởng tài chính | Đối chiếu AR/AP, tài khoản đối chiếu, số dư GL, tuổi nợ và khoản ngoại lệ |
| Trưởng kho | Số lượng, UOM, giá trị tồn và vị trí/kho |
| Trưởng vận hành | Thời gian cutover, khả năng phục hồi, tác vụ, giao diện và nhân sự trực |
| Data owner/Steward | Mapping khóa đối tác, dữ liệu bắt buộc, tính đầy đủ và chất lượng |
| Đội migration/IT | Run ID, batch, mapping version, log, trạng thái và đối soát kỹ thuật |
| Ban chỉ đạo | Quyết định GO/NO-GO, chấp nhận rủi ro hoặc hoãn chuyển đổi |

Hồ sơ cần lưu:
- Mã lượt chạy và thời điểm.
- Khóa nguồn sai và khóa nguồn đúng.
- Mapping version trước/sau.
- Báo cáo chênh lệch trước và sau R2.
- Người thực hiện và người kiểm tra.
- Quyết định hoãn/khôi phục hoặc phê duyệt tiếp tục.
- Biên bản xác nhận tài chính, kho, vận hành và ban chỉ đạo.
- Danh sách giao dịch ngoại tuyến OFF-09 và kết quả nhập.
- Theo dõi tác vụ nền, giao diện, kết nối và số dư sau khi mở lại.

Biên bản quyết định dự án, nhật ký kỹ thuật và xác nhận nghiệp vụ là ba loại bằng chứng khác nhau. Chúng liên kết với nhau nhưng không thay thế nhau.

## 13. Kiểm soát bảo mật và quyền với dữ liệu công nợ

Dữ liệu AR/AP có thể chứa thông tin thương mại, cá nhân và tài chính nhạy cảm. Trong quá trình trích xuất, kiểm thử và nạp:

- Giới hạn người xem file công nợ và file ngân hàng theo vai trò.
- Che thông tin cá nhân hoặc tài khoản ngân hàng khi không cần thiết cho kiểm thử.
- Dùng vùng staging có kiểm soát quyền và thời hạn lưu.
- Không gửi file công nợ đầy đủ qua email cá nhân hoặc kênh chia sẻ không được phê duyệt.
- Service account chỉ có quyền đọc/nạp đúng entity và phạm vi.
- Log lưu source key, target key, số tiền và trạng thái cần thiết nhưng không ghi secret.
- Phân tách người tạo mapping, người duyệt mapping và người ký đối soát khi khả thi.
- Thu hồi quyền vendor/consultant sau khi hoàn tất.

Đặc biệt, quyền xem công nợ theo đối tác phải tuân theo pháp nhân và nhiệm vụ. Nhân viên phụ trách BP-A không mặc nhiên được xem toàn bộ công nợ của BP-B hoặc dữ liệu ngân hàng nhà cung cấp.

## 14. Tiêu chí chấp nhận và bộ kiểm thử

### 14.1. Tiêu chí chấp nhận

| Mã | Tiêu chí | Bằng chứng |
|---|---|---|
| AC-OPEN-01 | Mỗi khoản mở có source key duy nhất và target BP đúng | Crosswalk và record-level reconciliation |
| AC-OPEN-02 | AR/AP được phân biệt, không bù trừ tùy tiện | Báo cáo subledger theo loại và đối tác |
| AC-OPEN-03 | Original amount, paid/cleared amount và open amount đúng | Đối chiếu chứng từ nguồn |
| AC-OPEN-04 | Due date và aging bucket đúng theo cutoff/policy | Aging report và test ngày biên |
| AC-OPEN-05 | Khoản thiếu due date không bị tự gán vào bucket quá hạn/chưa đến hạn | Exception report |
| AC-OPEN-06 | Tổng AR/AP open items khớp tài khoản đối chiếu GL, không ghi hai lần | Subledger-to-GL reconciliation |
| AC-OPEN-07 | Mapping đối tác không mất tiền tố hoặc gộp nhầm khóa | Source-to-target crosswalk |
| AC-OPEN-08 | Rerun cùng đầu vào không tạo khoản mở trùng | Rerun/idempotency evidence |
| AC-OPEN-09 | Record phụ thuộc BP thiếu trường bị từ chối và giữ trạng thái rõ | Reject log và dependency report |
| AC-OPEN-10 | Thanh toán thử sau R2 cập nhật đúng khoản mở và tiền gửi, không đổi snapshot chốt | Test transaction ledger |
| AC-OPEN-11 | Cutover có mốc quyết định và đủ thời gian khôi phục | Timeline và rehearsal evidence |
| AC-OPEN-12 | OFF-09 được nhập đúng một lần sau khi mở hệ thống | Offline transaction register và reconciliation |
| AC-OPEN-13 | Tài chính, kho, vận hành và ban chỉ đạo ký đúng phạm vi | Sign-off records |

### 14.2. Bộ test quan trọng

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| TC-ARAP-01 | Nạp AR-01 80 triệu và AR-02 50 triệu | Đúng BP-A/BP-B, tổng AR 130 |
| TC-ARAP-02 | Tính aging tại 30/09/2026 cho AR-01 due 25/09 | Quá hạn 5 ngày, bucket 1–30 |
| TC-ARAP-03 | Tính aging cho AR-02 due 12/10 | Chưa đến hạn, còn 12 ngày |
| TC-ARAP-04 | AP-01 70 triệu chưa có due date | Tuổi nợ chưa xác định; không suy diễn |
| TC-ARAP-05 | Chuẩn hóa A-09 và B-09 | Hai khóa vẫn phân biệt; không rút cùng thành 09 |
| TC-ARAP-06 | Nạp R1 với hai khoản bị hoán đổi | Phát hiện BP-A -30, BP-B +30 dù tổng AR 130 |
| TC-ARAP-07 | Reset/đảo R1 trong môi trường thử rồi chạy R2 | Mỗi source key đúng một khoản, không nạp chồng |
| TC-ARAP-08 | Bỏ trường bắt buộc của BP-B trong nhánh thử | BP-B bị từ chối; AR-02 không gán sang BP khác |
| TC-ARAP-09 | Thu 20 triệu cho AR-01 trong bản sao sau R2 | AR-01 còn 60, BP-B còn 50, tiền gửi 60 |
| TC-ARAP-10 | Kiểm tra GL và open items | Không ghi trùng AR/AP control balances |
| TC-ARAP-11 | Xử lý OFF-09 phát sinh lúc 21:55 | Nhập đúng một lần sau mở hệ thống, không vào snapshot 20:00 |
| TC-ARAP-12 | Quyết định lúc 22:45 khi R2 dự kiến xác nhận 23:10 | Hoãn và bắt đầu khôi phục đủ cửa sổ 75 phút |
| TC-ARAP-13 | Rehearsal độc lập R2 hoàn tất trước 22:35 | Chỉ GO khi số dư, quyền, kết nối, phục hồi và nhân sự đều xác nhận |
| TC-ARAP-14 | Báo cáo tuổi nợ theo đối tác | Drill-down được tới chứng từ, ngày đến hạn và số còn mở |

### 14.3. Bằng chứng nghiệm thu tối thiểu

- Snapshot nguồn tại cut-off và checksum/thời điểm.
- Danh sách AR/AP open items và crosswalk đối tác.
- Mapping version, quy tắc chuẩn hóa khóa và bảng mã.
- Aging report theo đối tác/chứng từ.
- Báo cáo đối soát subledger–GL và bảng cân đối thử.
- Nhật ký R1, defect, thao tác reset/đảo và nhật ký R2.
- Kết quả kiểm thử trường bắt buộc của BP-B.
- Bằng chứng giao dịch thu 20 triệu trong bản sao sau R2.
- Timeline rehearsal, thời gian rollback và quyết định GO/NO-GO.
- Register OFF-09 và đối soát sau mở hệ thống.
- Sign-off của trưởng tài chính, trưởng kho, trưởng vận hành và ban chỉ đạo.

## 15. Bài tập thực hành: đối chiếu công nợ và quyết định cutover CD-09

### Đề bài

Công ty CT09 dùng VND. Thời điểm chốt là **20:00 ngày 30/09/2026 theo giờ Việt Nam**. Đích là môi trường thử có thể đặt lại. Các giá trị dưới đây tính bằng triệu đồng. Hai phương án thử có công cụ và nhật ký riêng; không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi.

Dữ liệu nguồn:

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Bảng cân đối thử:
- Bên Nợ: phải thu 130, tồn kho 60, nguyên giá 120, tiền 40.
- Bên Có: hao mòn lũy kế 30, phải trả 70, vốn 250.
- Tổng mỗi bên là 350.
- Giá trị tài sản trong bảng nguồn là giá trị còn lại; không ghi thêm 90 vào sổ cái.
- Nếu nạp khoản mở đã tạo số dư tài khoản đối chiếu thì không nạp thêm tổng số dư tương ứng.

Lỗi R1:
- Chuẩn hóa rút A-09 và B-09 thành cùng khóa 09.
- AR-01 bị ánh xạ sang BP-B; AR-02 sang BP-A.
- Tổng AR vẫn 130 và GL vẫn cân.
- Theo quy ước chênh lệch đích trừ nguồn: BP-A âm 30, BP-B dương 30.
- Khoản quá hạn bị gán sai khách hàng.

Quy trình:
- Giữ nhật ký R1.
- Đánh dấu hai dòng sai, sửa bảng ánh xạ và reset/đảo hợp lệ trong môi trường thử trước R2.
- Không nạp chồng hai khoản mới.
- Chạy lại cùng đầu vào R2 phải giữ đúng một dòng cho từng khóa nguồn.
- Trong nhánh thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra đối tượng bị từ chối và thứ tự tải lại.
- Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản trước khi ký.
- Trong bản sao sau R2, thử thu 20 triệu cho AR-01. Khi đó BP-A còn 60, BP-B còn 50, tiền gửi tăng từ 40 lên 60. Loại giao dịch thử khỏi biên bản số dư lúc chốt.

Đồng hồ:
- 20:00–20:30: khóa giao dịch, dừng tác vụ/giao diện, chụp số dư nguồn và xác nhận bản phục hồi.
- 20:30–21:40: chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc.
- 21:40–22:10: đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi.
- 22:10: ước lượng sửa và chạy R2 mất 40 phút, kiểm chứng thêm 20 phút.
- 00:00 ngày 01/10: hạn đưa hệ thống đã xác minh trở lại phục vụ.
- Quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng. Mốc quyết định cuối là 22:45.
- Nếu tiếp tục theo ước lượng ban đầu, R2 chỉ được xác nhận lúc 23:10. Trưởng vận hành báo không còn đủ cửa sổ dự phòng, chủ nghiệp vụ không ký số liệu R1, ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45. Không chờ 23:10.
- Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và thử giao dịch hoàn tất trước 22:35. Chỉ phê duyệt khi số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực đều được xác nhận.
- Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55 phải được nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch; không cộng OFF-09 vào ảnh chốt 20:00.

**Yêu cầu:**

1. Xác định tuổi nợ của AR-01 và AR-02 tại ngày chốt; xử lý AP-01 khi thiếu due date.
2. Tính tổng AR, AP và kiểm tra bảng cân đối thử.
3. Phân tích sai lệch R1 theo từng BP và giải thích vì sao tổng AR/GL cân không đủ để ký.
4. Nêu các bước bắt buộc trước R2 và tiêu chí xác nhận R2.
5. Phân tích nhánh BP-B bị thiếu trường bắt buộc.
6. Tính số dư sau khi thu thử 20 triệu cho AR-01 và giải thích vì sao không cập nhật ảnh chốt.
7. Tính mốc quyết định cuối và đưa ra quyết định theo đồng hồ cutover.
8. Nêu cách xử lý OFF-09 và bằng chứng bàn giao cần lưu.

### Tự đối chiếu

**Tuổi nợ tại 30/09/2026:**
- AR-01/BP-A: due 25/09, quá hạn 5 ngày, bucket 1–30 ngày.
- AR-02/BP-B: due 12/10, còn 12 ngày, bucket chưa đến hạn.
- AP-01/BP-C: chưa có due date; giữ trạng thái chưa xác định và yêu cầu xác minh nguồn/điều khoản. Không tự coi là quá hạn chỉ vì chưa thanh toán.

**Tổng công nợ:**
- AR = 80 + 50 = 130 triệu.
- AP = 70 triệu.

**Bảng cân đối:**

\[
Nợ=130+60+120+40=350
\]

\[
Có=30+70+250=350
\]

Bảng cân đối thử cân. Tài sản cố định có giá trị còn lại 90 triệu nhưng được thể hiện bằng nguyên giá 120 và hao mòn 30; không ghi thêm 90. Open items AR/AP nếu đã tạo số dư tài khoản đối chiếu thì không nạp lại số dư tổng tương ứng.

**Sai lệch R1:**

| BP | Đúng | R1 | Chênh lệch đích trừ nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| Tổng | 130 | 130 | 0 |

Tổng AR và GL cân nhưng mapping đối tác sai, làm khoản quá hạn của A-09 nằm dưới BP-B. Báo cáo tuổi nợ, người chịu trách nhiệm thu hồi và đối chiếu chứng từ đều sai. Vì vậy R1 không được ký.

**Trước R2:**
- Bảo toàn log/snapshot R1.
- Đánh dấu hai record sai.
- Xác minh chưa có giao dịch sử dụng các khoản sai.
- Sửa crosswalk giữ nguyên A-09 và B-09, ánh xạ lần lượt sang BP-A/BP-B.
- Reset hoặc đảo hợp lệ trong môi trường thử.
- Xác minh không còn bản ghi R1 sai và không có duplicate.
- Chạy R2 cùng snapshot, ghi attempt/mapping version và kiểm tra từng source key.

R2 đạt khi AR-01 duy nhất ở BP-A với 80 triệu và due 25/09; AR-02 duy nhất ở BP-B với 50 triệu và due 12/10; tổng AR 130; chênh từng BP bằng 0; tài khoản đối chiếu không bị ghi trùng.

**Nhánh thiếu trường BP-B:**
- BP-B bị từ chối với mã lỗi rõ.
- AR-02 không được gán sang BP-A hoặc đối tác thay thế.
- Khoản mở phụ thuộc được giữ reject/blocked/waiting dependency.
- Batch chưa được ACCEPTED khi còn unresolved.
- Sau khi bổ sung trường và xác nhận BP-B, chỉ retry phần đủ điều kiện; giữ lịch sử attempt trước.

**Thu thử 20 triệu sau R2 trong bản sao:**
- AR-01: 80 − 20 = 60 triệu.
- AR-02: vẫn 50 triệu.
- Tổng AR sau thử: 110 triệu.
- Tiền gửi: 40 + 20 = 60 triệu.
- Đây là giao dịch sau cut-off trong bản sao thử, không thay đổi số dư mở đầu kỳ 20:00 ngày 30/09.

**Quyết định cutover:**

\[
45+15+15=75\text{ phút}
\]

\[
00{:}00-75\text{ phút}=22{:}45
\]

R2 theo ước lượng hoàn tất 23:10, muộn hơn mốc quyết định 22:45. Chủ nghiệp vụ chưa ký R1 và trưởng vận hành xác nhận không còn đủ cửa sổ dự phòng. Quyết định phù hợp là hoãn và bắt đầu khôi phục trước hoặc tại 22:45, không chờ 23:10. Lần rehearsal độc lập sau đó chỉ GO khi R2 đúng khóa, hoàn tất trước 22:35 và số dư, phân quyền, kết nối, phục hồi, nhân sự trực đều được xác nhận.

**OFF-09:** ghi vào offline register với source key, thời điểm 21:55, owner và trạng thái. Sau khi mở giao dịch, nhập đúng một lần vào hệ thống được chọn; kiểm tra duplicate và đối soát. Không cộng vào snapshot 20:00.

**Bàn giao:** trưởng tài chính ký AR/AP và GL; trưởng kho ký lượng/giá trị; trưởng vận hành xác nhận thời gian và khả năng phục hồi; ban chỉ đạo ký quyết định cuối. Lưu run ID, thời điểm, khóa sai/đúng, chênh lệch trước/sau, người thực hiện/kiểm tra, quyết định, register OFF-09 và theo dõi tác vụ/giao diện/số dư sau mở lại.

## 16. Checklist nghiệm thu công nợ và tuổi nợ

1. **Cut-off:** ngày giờ và múi giờ chốt đã được thống nhất, freeze và snapshot có bằng chứng?
2. **Scope:** đã xác định pháp nhân, khách hàng, nhà cung cấp, tài khoản và loại khoản mở?
3. **Partner mapping:** source key nguyên gốc ánh xạ duy nhất tới BP đúng; không mất tiền tố hoặc gộp nhầm?
4. **Document reference:** mỗi khoản truy được về hóa đơn/chứng từ nguồn?
5. **Amounts:** original, paid/cleared, credit/offset và open amount khớp?
6. **Due date:** ngày đến hạn có nguồn rõ; khoản thiếu ngày được đánh dấu chưa xác định?
7. **Aging:** bucket dùng đúng cutoff, due date, lịch ngày và quy tắc ranh giới?
8. **AR/AP:** hai loại công nợ được tách đúng; không bù trừ tùy tiện?
9. **Currency:** tiền tệ giao dịch, tỷ giá và giá trị hạch toán được đối chiếu?
10. **Subledger–GL:** tổng open items khớp tài khoản đối chiếu, không nạp trùng số dư tổng?
11. **Other opening balances:** tồn kho, tài sản, tiền gửi và vốn được đối chiếu theo chiều nghiệp vụ?
12. **Rerun:** R1/R2 và mọi attempt có log; rerun không tạo duplicate?
13. **Rejected records:** đối tác thiếu trường hoặc dependency chưa có được từ chối/giữ chờ đúng cách?
14. **Post-load transaction:** giao dịch thử sau R2 được tách khỏi ảnh chốt?
15. **Offline transaction:** OFF-09 được nhập đúng một lần sau khi mở hệ thống?
16. **Cutover clock:** mốc quyết định có bảo toàn đủ thời gian rollback, xác minh và dự phòng?
17. **Security:** file công nợ, thông tin ngân hàng và dữ liệu cá nhân được bảo vệ?
18. **Sign-off:** tài chính, kho, vận hành và ban chỉ đạo ký đúng phạm vi?
19. **Operations:** sau mở hệ thống, tác vụ nền, giao diện, kết nối, số dư và khoản mở được theo dõi?

## Ghi nhớ

Chuyển công nợ phải thu/phải trả phải giữ được **đúng đối tác, đúng chứng từ, đúng số tiền còn mở và đúng hạn thanh toán** tại thời điểm cut-off. Tuổi nợ được tính theo due date và ngày chốt đã thống nhất; dữ liệu thiếu hạn phải được giữ là chưa xác định, không suy diễn. Đối soát theo từng BP và chứng từ quan trọng không kém tổng AR/AP và GL, vì lỗi hoán đổi hai đối tác có thể giữ nguyên tổng 130 triệu nhưng làm sai khoản quá hạn và người chịu trách nhiệm. Trong diễn tập CD-09, phải giữ log R1, sửa mapping A-09/B-09, reset/đảo hợp lệ rồi chạy R2 không trùng; quyết định hoãn phải dựa trên mốc 22:45 để bảo toàn 75 phút khôi phục. Chỉ GO khi số dư, quyền, kết nối, phục hồi và nhân sự trực được xác nhận; giao dịch thử và OFF-09 phải được tách khỏi ảnh chốt 20:00 và đối soát riêng.
