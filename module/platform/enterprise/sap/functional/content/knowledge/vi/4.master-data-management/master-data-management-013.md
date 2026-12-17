# Kiểm tra phạm vi khóa Business Partner theo tổ chức mua hàng và mã công ty trước khi ngừng giao dịch

## 1. “Khóa nhà cung cấp” phải được diễn đạt bằng hành vi cần chặn

Một Business Partner có thể có dữ liệu mua hàng theo purchasing organization, dữ liệu kế toán theo company code và dữ liệu chung dùng cho nhiều chức năng. Vì vậy, yêu cầu “khóa nhà cung cấp” chưa đủ để thiết lập hoặc kiểm thử.

Cần nói rõ: chặn đơn mua mới ở tổ chức nào, có tiếp nhận đơn cũ không, có cho ghi nhận hóa đơn không, có ngăn thanh toán các khoản đã tồn tại không, ai được giải phóng và khi nào hồ sơ được chuyển sang trạng thái ngừng sử dụng.

Trong **SAP_FUNCTIONAL**, các quyết định này phải nhất quán giữa mua hàng, logistics và tài chính, cùng kiểm soát chi phí khi có tác động liên quan. Functional cần đối chiếu dữ liệu chủ, chứng từ và bút toán để chứng minh khóa đúng phạm vi, không làm mất nghĩa vụ đã phát sinh hoặc mở lại giao dịch ngoài ý định.

Bài dùng tình huống **TM-08 · Từ đơn mua đến khóa sổ công ty thương mại**, nhánh `thuong-mai`. Mục tiêu tập trung vào NCC-08 và các kiểm soát trước khi ngừng giao dịch; không triển khai toàn bộ chuỗi bán hàng, kho và khóa sổ của tình huống.

## 2. Dữ kiện cần dùng của TM-08

### 2.1. Phạm vi và hồ sơ

Công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam; chốt sổ lúc 23:59 ngày 30/06/2026. Ca chính dùng VND; thuế, chiết khấu và chênh lệch tỷ giá bằng 0. HH-08 tính theo chiếc; tồn đầu và phải trả của ca chính bằng 0. Giá mua ban đầu 100.000 đồng/chiếc.

NCC-08 có mã đăng ký mẫu **DK08**, tài khoản thử **TK08** và quyền bán HH-08 cho tổ chức mua **M01** đến 30/06. Hồ sơ đề nghị mới **NCC-88** cũng khai DK08 nhưng có tài khoản khác; phải chuyển xác minh trước khi cấp mã. Người yêu cầu, người xác minh và trưởng mua phê duyệt phải được tách.

“Quyền bán HH-08 cho M01 đến 30/06” là dữ kiện về phạm vi nguồn cung của bài. Nó không tự là quyền truy cập SAP của người dùng, cũng không mặc định được biểu diễn bằng một trường hiệu lực duy nhất trong BP. Cần xác định dữ liệu nguồn cung hoặc cơ chế kiểm soát được dùng trong hệ thống thực hành.

### 2.2. Các mốc liên quan đến đình chỉ và hoàn tất đơn cũ

| Ngày | Mã | Dữ kiện |
|---|---|---|
| 01/06 | PR-08 | Duyệt nhu cầu 100 chiếc |
| 02/06 | PO-08 | Đặt 100 chiếc NCC-08, tổng 10.000.000 đồng |
| 04/06 | GR-81, IV-81 | Nhận 60 chiếc, chấp nhận hóa đơn 6.000.000 đồng, chưa trả |
| 05/06 | HOLD-08 | Đình chỉ mua mới do đề nghị đổi tài khoản; PO-08 còn 40 chiếc |
| Trước 07/06 | Phép thử đơn mới | Thử đặt thêm 10 chiếc NCC-08 tại M01; phải chặn |
| 07/06 | GR-82, IV-82 | Sau phê duyệt tiếp tục đơn cũ, nhận 40 chiếc; hóa đơn 4.000.000 đồng |
| 16/06 | Xác minh | Kiểm soát viên xác minh qua đầu mối đã đăng ký; bác đổi ngân hàng, tiếp tục TK08 |
| 18/06 | PAY-08/P1 | Nhánh mô phỏng thanh toán NCC-08 cho IV-81 và IV-82 tổng 10.000.000 đồng |

Trưởng mua chỉ duyệt nhận nốt PO-08, **không mở quyền đặt mới**. Kế toán khóa thanh toán độc lập đến khi xác minh ngày 16/06. Người đề nghị không được tự gỡ khóa.

Đơn mới 10 chiếc là phép thử kiểm soát, không làm lượng PO-08 thành 110. Sau khi đã hoàn tất đúng đơn cũ, tổng lượng nhận của PO-08 vẫn là 100 chiếc.

## 3. Phân biệt các lớp khóa

| Lớp kiểm soát | Đối tượng hoặc phạm vi cần xác định | Mục tiêu tiêu biểu |
|---|---|---|
| Khóa mua theo tổ chức | Supplier/BP và purchasing organization | Hạn chế nghiệp vụ mua trong M01 theo thiết kế |
| Khóa mua trung tâm | Supplier/BP trong phạm vi mua rộng hơn | Hạn chế trên các tổ chức mua thuộc phạm vi được chỉ định |
| Khóa hạch toán | Supplier và company code hoặc phạm vi trung tâm | Hạn chế ghi nhận kế toán theo chức năng được cấu hình |
| Khóa thanh toán cấp đối tác | Tài khoản supplier theo company code hoặc phạm vi ứng dụng | Ngăn các khoản mục của đối tác đi vào thanh toán theo quy tắc |
| Khóa riêng hóa đơn/khoản mục | IV-81 hoặc dòng công nợ cụ thể | Giữ một khoản chờ xử lý mà không mặc định giữ mọi khoản khác |
| Kiểm soát nguồn cung | Supplier, vật tư, tổ chức/plant, thời gian và dữ liệu liên quan | Kiểm soát được phép mua từ nguồn đó trong phạm vi cụ thể |
| Dấu ngừng dùng, cờ xóa hoặc lưu trữ | Những lớp dữ liệu được công cụ hỗ trợ | Kết thúc sử dụng hoặc chuẩn bị quản lý vòng đời dữ liệu |

Các lớp có thể cùng tồn tại. Không nên dùng một từ “blocked” làm tên trạng thái duy nhất cho toàn bộ BP.

### 3.1. Khóa mua không tự là khóa thanh toán

Một khóa đặt hàng ở M01 không tự chứng minh IV-81 bị loại khỏi đề xuất trả tiền tại TM01. Phải có kiểm soát thanh toán phù hợp và bằng chứng ở bước thanh toán.

SAP phân biệt bảo trì khóa mua theo dữ liệu purchasing organization của supplier với các phạm vi khác. Tài liệu cũng nhắc cần xem xét các chứng từ còn mở khi khóa nguồn cung. [SAP Learning — Blocking Sources of Supply](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/blocking-sources-of-supply).

### 3.2. Khóa hạch toán khác khóa thanh toán

Nếu mục tiêu của TM-08 là giữ tiền chờ xác minh nhưng vẫn ghi nhận hóa đơn đúng của 40 chiếc tiếp nhận ngày 07/06, không được tùy ý dùng một khóa làm ngừng mọi hạch toán rồi coi đó là đáp ứng yêu cầu.

Khóa thanh toán giữ khả năng xử lý công nợ theo quy tắc nhưng ngăn trả tiền. Khóa hạch toán có thể ảnh hưởng những nghiệp vụ ghi nhận khác. Functional phải chọn và thử đúng chức năng thay vì suy từ vị trí nút trên màn hình.

### 3.3. Khóa đối tác khác khóa khoản mục

SAP có các chức năng quản lý khóa tại tài khoản supplier và tại các khoản mục mở. Chúng có phạm vi khác nhau. [SAP Help — Manage Payment Blocks](https://help.sap.com/docs/s4hana-cloud-best-practices/accounts-payable-j60-pl/manage-payment-blocks).

Nếu chỉ khóa IV-81 trong một nhánh thử không có khóa đối tác, IV-82 vẫn có thể được đề xuất khi đáp ứng các điều kiện thanh toán khác. Nếu khóa đối tác còn tác dụng, chỉ gỡ khóa IV-81 chưa đủ chứng minh nó được trả.

### 3.4. Khóa thanh toán phải xét kênh xử lý

Không mặc định một lý do khóa có cùng tác dụng với chương trình tự động và thanh toán thủ công. Cần kiểm tra thuộc tính của khóa, quyền và cơ chế xử lý trong hệ thống.

Tài liệu SAP mô tả các thuộc tính như khả năng thay đổi khóa trong đề xuất và tác động đối với thanh toán thủ công. Vì vậy, ca kiểm thử phải xét đường xử lý thực tế mà doanh nghiệp sử dụng. [SAP Help — Payment Block Code](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3c916ef10fc240c9afc594b346ffaf77/cbf3a301ef27493c8c714bdf3541c8a6.html).

## 4. Đọc đúng dữ liệu BP trước khi thay đổi

### 4.1. Xác nhận thực thể và liên kết supplier

Tìm NCC-08 bằng khóa đã được giao, kiểm tra DK08, thông tin chung và liên kết supplier trong hệ thống. Không chọn một hồ sơ có tên gần giống rồi sửa trạng thái.

NCC-88 có cùng DK08 và tài khoản khác là dấu hiệu cần xác minh, không đủ để kết luận ngay là hồ sơ hợp lệ, gian lận hay cần tự động gộp. Theo dữ kiện, phải đưa hồ sơ này qua xác minh trước khi cấp mã; không dùng NCC-88 như đường vòng để tiếp tục mua khi NCC-08 đang bị hạn chế.

### 4.2. Xác nhận hai phạm vi tổ chức

- Phần mua hàng của NCC-08 tại **M01**: vai trò supplier purchasing, thường là FLVN01 trong vai trò chuẩn.
- Phần tài chính của NCC-08 tại **TM01**: vai trò supplier FI, thường là FLVN00 trong vai trò chuẩn.
- Các trường trung tâm hoặc phạm vi rộng hơn nếu hệ thống đang dùng chúng.

Sự hiện diện của một khóa trung tâm có thể làm kết quả khác với việc chỉ khóa M01 hoặc TM01. Cần đọc trạng thái thực tế của các lớp, không chỉ ô vừa sửa.

### 4.3. Chụp mốc chứng từ mở

Tại thời điểm HOLD-08 ngày 05/06, theo dữ kiện:

```text
Số lượng PO-08 đặt = 100 chiếc
Đã nhận = 60 chiếc
Còn mở = 40 chiếc
Hóa đơn đúng đã ghi nhận = 6.000.000 đồng
Thanh toán NCC-08 đã hoàn tất = 0 đồng
Phải trả NCC-08 = 6.000.000 đồng
```

Giữ số chứng từ thực tế tương ứng PO-08, GR-81, IV-81 và các tham chiếu kế toán. Các mã TM-08 là nhãn tình huống; khi thực hành phải lưu khóa SAP thật và nối lại với nhãn.

Khóa dữ liệu chủ không tự xóa 40 chiếc còn mở hoặc khoản phải trả 6.000.000 đồng. Không xóa dòng đơn hoặc đảo hóa đơn đúng chỉ để làm danh sách “không còn mở”.

## 5. Lập ma trận hành vi cho HOLD-08

Trước khi thao tác, ghi rõ kết quả mong đợi:

| Hành động | Trong HOLD-08 trước xác minh | Căn cứ của bài |
|---|---|---|
| Tạo đơn mới thêm 10 chiếc NCC-08/M01 | Bị chặn | Đình chỉ mua mới |
| Giữ phần còn mở 40 chiếc PO-08 | Giữ nguyên | Không hủy nghĩa vụ đơn cũ |
| Nhận nốt 40 chiếc ngày 07/06 | Chỉ thực hiện sau phê duyệt của trưởng mua, đúng PO-08 | Ngoại lệ tiếp tục đơn cũ có phạm vi |
| Ghi nhận IV-82 đúng 4.000.000 đồng | Theo luồng nghiệp vụ được phép và đủ điều kiện | Công nợ vẫn cần phản ánh hàng nhận đúng |
| Thanh toán IV-81 và IV-82 trước xác minh | Bị khóa theo kiểm soát thanh toán của bài | Chưa xác minh ngân hàng |
| Người đề nghị tự gỡ khóa | Không được | Phân tách trách nhiệm |
| Dùng hồ sơ NCC-88 để đặt lại | Chưa được cấp mã/đưa vào dùng trước xác minh | Không bỏ qua định danh và xác minh |

### Một cờ khóa chưa chắc đáp ứng cả ma trận

Yêu cầu “chặn đơn mới nhưng tiếp nhận nốt đơn cũ” là quy tắc nghiệp vụ. Functional cần kiểm tra cơ chế khóa chuẩn, trạng thái chứng từ, quyền và luồng ngoại lệ trong edition/release đang dùng.

Nếu một lựa chọn khóa làm dừng cả bước nhận hoặc hóa đơn cần tiếp tục, không được tự gỡ toàn bộ để vượt bước. Cần thiết kế cách xử lý được hỗ trợ để đạt đúng ma trận và có phê duyệt. Không khẳng định một checkbox BP luôn tự tạo được ngoại lệ riêng cho PO-08.

Mục tiêu nghiệm thu là hành vi đầu cuối: sau khi nhận nốt 40, thử đơn mới vẫn phải bị chặn. Chỉ xem giá trị trường khóa chưa đủ chứng minh điều này.

## 6. Thực hiện và kiểm chứng theo môi trường SAP

### 6.1. Ghi rõ edition, release và ứng dụng

Tên và vị trí trường có thể thay đổi. SAP đã có thay đổi vị trí các trường khóa supplier trong Maintain Business Partner của Public Edition; vì vậy, hướng dẫn thao tác phải kèm ngữ cảnh sản phẩm, không dựa vào ảnh của phiên bản khác. [SAP KBA 3536697 — Supplier Blocking Fields](https://userapps.support.sap.com/sap/support/knowledge/en/3536697).

Có thể sử dụng ứng dụng bảo trì BP và công cụ quản lý payment blocks được hỗ trợ. Một số transaction cũ có thể điều hướng sang BP trong hệ thống tương ứng. Không coi việc nhớ transaction là bằng chứng đang thao tác đúng phạm vi.

### 6.2. Quy trình thay đổi có bằng chứng

1. Xác định NCC-08, M01 và TM01 cùng trạng thái trung tâm liên quan.
2. Ghi mốc PO, lượng còn mở, công nợ và các khóa hiện có.
3. Chọn kiểm soát theo thiết kế đã thống nhất, kèm lý do HOLD-08.
4. Thực hiện bằng người có quyền được giao và lưu thay đổi.
5. Đọc lại đúng phạm vi tổ chức, kiểm tra lịch sử nếu có.
6. Chạy ca đơn mới và ca thanh toán thử phù hợp.
7. Kiểm tra quy trình tiếp tục PO-08 theo phê duyệt và thử lại đơn mới sau đó.
8. Ghi kết quả, giới hạn và bất kỳ phần nào chưa được kiểm chứng.

Lý do khóa cần đủ nghĩa, chẳng hạn đề nghị đổi ngân hàng đang xác minh. Không ghi một lý do chất lượng hàng hóa nếu dữ kiện cho biết hàng đều đạt và vấn đề là tài khoản nhận tiền.

### 6.3. Kiểm tra người không có thẩm quyền

Dùng tài khoản thử theo phân công để xác minh người đề nghị không tự gỡ được khóa hoặc đổi dữ liệu được bảo vệ. Bằng chứng phải chỉ ra hành động bị ngăn và vai trò thực tế.

Một quy trình trên giấy không chứng minh kiểm soát đã có hiệu lực. Ngược lại, BP role FLVN00/FLVN01 của đối tác không phải quyền người dùng để duyệt hoặc gỡ khóa.

## 7. Hoàn tất đơn cũ mà không mở mua mới

### 7.1. Ngày 07/06: giữ đúng tham chiếu PO-08

Sau phê duyệt tiếp nhận phần còn lại:

```text
Nhận lần 1 = 60 chiếc
Nhận lần 2 = 40 chiếc
Tổng nhận PO-08 = 100 chiếc
Còn mở theo số lượng của bài = 0 chiếc
```

IV-81 là 6.000.000 đồng; IV-82 là 4.000.000 đồng. Chưa thanh toán thì:

```text
Phải trả NCC-08 = 6.000.000 + 4.000.000
                 = 10.000.000 đồng
```

Phép thử thêm 10 chiếc đã bị chặn không tạo thêm đơn được chấp nhận, không thêm nhận hàng và không tăng công nợ của ca chính.

Cần kiểm tra không có đơn thay thế hoặc dòng mới được tạo ngoài ý định. Không dùng phê duyệt nhận PO-08 như phê duyệt chung cho mọi mua mới từ NCC-08.

### 7.2. Bằng chứng sau tiếp nhận

- Phê duyệt có đúng PO-08 và lượng còn lại 40 không?
- GR-82 tham chiếu đúng đơn/dòng và lượng không?
- IV-82 ghi đúng 4.000.000 đồng và liên kết nhận hàng theo quy trình không?
- Trạng thái khóa mua mới còn đúng phạm vi M01 không?
- Công nợ 10.000.000 còn được giữ khỏi thanh toán trước xác minh không?

Không kết luận “đã ngừng supplier” chỉ vì PO-08 đã nhận đủ. Vẫn còn nghĩa vụ kế toán và kiểm soát tài khoản cần hoàn tất.

## 8. Ngày 16/06: giải quyết ngân hàng và mở đúng phần cần thiết

Kiểm soát viên xác minh qua đầu mối đã đăng ký. Hồ sơ đổi ngân hàng bị bác, tiếp tục dùng **TK08** đã xác minh.

Kết quả cần lưu:

- Nội dung đề nghị đổi và liên kết HOLD-08.
- Kết quả xác minh, thời điểm 16/06 và người xác nhận.
- Quyết định không sử dụng tài khoản đề nghị mới.
- TK08 vẫn là dữ liệu thử được xác nhận cho thanh toán của ca.
- Phê duyệt xử lý khóa thanh toán theo phân quyền.

Gỡ khóa thanh toán sau xác minh không đồng nghĩa gỡ khóa mua mới. Ma trận trạng thái sau quyết định phải thể hiện riêng hai phần này.

| Phạm vi | Sau xác minh theo ca chính |
|---|---|
| Mua mới NCC-08/M01 | Vẫn không được mở chỉ vì ngân hàng đã xác minh |
| Tiếp tục PO-08 | Đã hoàn tất 100 chiếc theo phê duyệt |
| Thanh toán nghĩa vụ đúng NCC-08/TM01 | Có thể tiếp tục quy trình sau giải phóng đúng quyền và đủ các điều kiện khác |
| Tài khoản dùng cho ca thử | TK08 |
| NCC-88 | Không tự được cấp mã từ việc thấy cùng DK08 |

Không tự ghi một số tài khoản mới vào master rồi coi xác minh đã hoàn tất. Trong bài chỉ dùng mã tài khoản thử, không dùng tài khoản thật.

## 9. Liên hệ với PAY-08: mở khóa không phải đã trả tiền

Chỉ dùng tệp giả lập trong môi trường thử. Ngày 18/06:

- P1 của NCC-08 trả IV-81 và IV-82, tổng 10.000.000 đồng.
- P2 của VC-01 trả IN-08, 1.000.000 đồng.
- NV-LAP lập lô; NV-DUYET kiểm tra và duyệt tổng PAY-08 là 11.000.000 đồng trước khi gửi trong mô phỏng.

Bài này dùng P1 để kiểm tra tác động giải phóng khóa NCC-08. Không ghi 11.000.000 thành tiền trả NCC-08, vì 1.000.000 thuộc VC-01.

### 9.1. Các trạng thái cần phân biệt

| Mốc mô phỏng | Kết luận được phép về NCC-08 |
|---|---|
| 09:00 ACK-08 báo nhận tệp | P1 còn chờ kết quả; chưa đủ chứng minh đã trả hoặc clearing |
| 09:03 mất phản hồi P1 | Tra cứu theo mã gốc; không tạo P1 mới hoặc gửi lại toàn bộ lô chỉ vì thiếu phản hồi |
| 09:10 BK-81 ghi nợ 10.000.000 cho P1 | Đối chiếu đúng IV-81 và IV-82, xác nhận chỉ một lần chi và trạng thái công nợ tương ứng |

Sau khi mô phỏng và ghi nhận/clearing được đối chiếu đúng:

```text
Phải trả NCC-08 đầu ca = 0
Hóa đơn đúng = 10.000.000
Thanh toán đúng = 10.000.000
Phải trả NCC-08 còn lại = 0 đồng
```

Đây là kết quả của cả quy trình có bằng chứng, không phải tác động tự động của việc bỏ dấu payment block.

### 9.2. Phần VC-01 không làm thay đổi khóa NCC-08

Trong mô phỏng, P2 bị từ chối và sau đó có P2R trong lô PAY-08R chỉ dành cho phần đó. Không dùng vấn đề của VC-01 để tạo lại hóa đơn NCC-08 hoặc trả P1 lần thứ hai.

Cần giữ lịch sử riêng theo đối tác, hóa đơn và mã lệnh. Đây cũng là cách chứng minh khóa cấp supplier không bị nhầm với trạng thái của cả lô thanh toán.

## 10. Nhánh thử riêng: chỉ khóa IV-81

Đặt lại dữ liệu hoặc dùng bộ thử độc lập. Nhánh này **không có khóa thanh toán cấp đối tác**; các điều kiện khác của thử nghiệm được chuẩn bị phù hợp. Chỉ khóa IV-81.

| Khoản | Số tiền | Kỳ vọng trong nhánh |
|---|---:|---|
| IV-81 | 6.000.000 đồng | Không được đề xuất thanh toán do khóa riêng |
| IV-82 | 4.000.000 đồng | Vẫn có thể được đề xuất nếu không có điều kiện chặn khác |

Mục tiêu là chứng minh khóa khoản mục có phạm vi khác khóa đối tác. Không kết luận IV-82 chắc chắn đã được trả chỉ vì nó có thể vào đề xuất.

Nếu thực tế cả hai đều bị loại, kiểm tra khóa cấp đối tác, ngày đến hạn, phương thức, quyền, ngân hàng và điều kiện khác. Không gỡ tất cả khóa để cố đạt kỳ vọng mà không hiểu nguyên nhân.

Nếu gỡ riêng IV-81 trong khi khóa cấp đối tác còn tồn tại ở một bộ dữ liệu khác, hành động đó chưa đủ để mở toàn bộ đường thanh toán. Các kết quả của hai nhánh không được cộng vào số dư ca chính.

## 11. Nhánh thử riêng: bản nháp IV-81 vượt số lượng

Dữ kiện của nhánh:

- Nhận đúng 60 chiếc cho phần IV-81.
- Dung sai số lượng bằng 0.
- Đơn giá đúng 100.000 đồng/chiếc.
- Bản nháp đề nghị 61 chiếc phải được giữ chờ xử lý sai lệch.
- Chỉ ghi bản đúng 60 chiếc và kiểm soát bản trùng cùng nhà cung cấp, số hóa đơn và giá trị theo yêu cầu bài.

```text
Giá trị đúng = 60 × 100.000 = 6.000.000 đồng
Giá trị bản nháp sai = 61 × 100.000 = 6.100.000 đồng
Vượt = 1 chiếc = 100.000 đồng
```

Đây là kiểm soát riêng tại hóa đơn, độc lập với khóa đối tác HOLD-08. Giữ nháp 61 không làm công nợ đúng đã ghi thành 6.100.000 đồng. Không cộng bản nháp vào công nợ hoặc tạo thêm thanh toán để xử lý nó.

Cần kiểm tra công cụ và thiết lập của hệ thống để bảo đảm bản sai ở trạng thái yêu cầu. Không mặc định chỉ cấu hình một dung sai bằng 0 sẽ luôn tạo đúng loại nháp hoặc đúng chặn trùng trong mọi ứng dụng.

Bằng chứng cần có dữ liệu nhập, thông báo, trạng thái nháp, chứng từ đúng 60 và kết quả thử lại bản trùng. Không đánh đồng “lưu được nháp” với “đã ghi công nợ”.

## 12. Nhánh thử riêng: nhu cầu mới chuyển sang NCC-09

Nhu cầu mới 10 chiếc chỉ chuyển sang NCC-09 sau khi xác nhận **chưa có đơn mua thay thế**. Đây là nhánh độc lập, không tăng lượng hoặc công nợ của PO-08 trong ca chính.

Cần kiểm tra:

1. Nhu cầu 10 chiếc chưa được đáp ứng bằng một đơn khác.
2. NCC-09 có dữ liệu và quyền nguồn cung phù hợp theo bài thử.
3. Yêu cầu mới có tham chiếu để tránh hai người cùng tạo đơn thay thế.
4. Không dùng NCC-88 đang chờ xác minh để bỏ qua khóa NCC-08.
5. PO-08 và phần 40 chiếc cũ không bị đổi nhà cung cấp hoặc nhân đôi ngoài phương án.

Chuyển nguồn cho nhu cầu mới khác với sửa nguồn trên nghĩa vụ đang thực hiện. Phải theo dõi hai việc bằng chứng từ và quyết định riêng.

## 13. Trước khi ngừng dùng hồ sơ NCC-08

### 13.1. Đối chiếu nghĩa vụ còn lại

Tại bước ngừng sử dụng, cần kiểm tra theo mốc thực tế của ca:

| Nội dung | Kết quả cần chứng minh trong TM-08 |
|---|---|
| PO-08 | Đặt 100, nhận 60 + 40 = 100; không còn lượng chưa nhận của bài |
| Đơn mới thử 10 | Không có đơn được chấp nhận ngoài ý định |
| Hóa đơn đúng | IV-81 6 triệu và IV-82 4 triệu, không ghi thêm bản trùng |
| Thanh toán NCC-08 | P1/BK-81 được đối chiếu đúng một lần 10 triệu trong mô phỏng |
| Công nợ NCC-08 | Còn 0 sau ghi nhận/clearing đúng |
| Ngân hàng | Bác tài khoản mới; giữ lịch sử và TK08 theo quyết định |
| Quyền mua mới | Không được mở lại ngoài phê duyệt |
| Hồ sơ định danh | NCC-88 vẫn được xử lý theo xác minh, không tạo đường vòng |

Đối chiếu số dư 0 chưa đủ nếu còn nháp, đơn thay thế, chứng từ chưa xử lý hoặc lỗi tích hợp trong phạm vi. Cần kiểm tra cả chứng từ và trạng thái liên quan, không chỉ tổng công nợ.

### 13.2. Ngừng dùng khác xóa lịch sử

Có thể cần trạng thái ngừng giao dịch, cờ xóa hoặc quy trình lưu trữ theo mô hình của hệ thống. Những cơ chế này khác nhau và không tự thay thế các khóa đã kiểm thử.

SAP nêu lưu trữ dữ liệu supplier có những điều kiện về cờ, dữ liệu phụ thuộc, giao dịch và khoản mục. Vì vậy, không suy rằng công nợ về 0 đồng nghĩa có thể xóa ngay BP cùng lịch sử. [SAP Help — Supplier Archiving Checks](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/d56edf94353d4beeabb7f9b90adf081a/2555d7531a4d424de10000000a174cb4.html).

Bài yêu cầu giữ lịch sử. Không xóa PO-08, IV-81, IV-82 hoặc bằng chứng HOLD-08 để làm danh sách dữ liệu gọn hơn. Không xóa tài khoản thử cũ chỉ vì đề nghị mới đã bị bác khi nó còn cần làm căn cứ đối chiếu.

### 13.3. Kiểm tra các vai trò và phạm vi khác nếu có

Một BP có thể có nhiều purchasing organization, company code hoặc cả chức năng khách hàng. Trước khi dùng khóa trung tâm hoặc kết thúc toàn bộ BP, cần xác nhận phạm vi bị ảnh hưởng.

TM-08 chỉ giao dữ kiện M01/TM01 cho nhánh này. Không tự kết luận BP không có vai trò khác; nếu thực hành trên dữ liệu thật của môi trường học, phải đọc những phần liên quan và ghi rõ phạm vi đã kiểm tra.

## 14. Ma trận kiểm thử tối thiểu

| Mã | Phép thử | Kết quả mong đợi |
|---|---|---|
| BP-B01 | Tạo thêm 10 chiếc NCC-08/M01 trước 07/06 | Bị chặn; không sinh nghĩa vụ mới được chấp nhận |
| BP-B02 | Đọc lại PO-08 và IV-81 sau HOLD-08 | Giữ 40 chiếc mở và 6.000.000 phải trả tại mốc 05/06 |
| BP-B03 | Nhận nốt 40 theo duyệt PO-08 | Có GR-82/IV-82 đúng; không mở mua mới |
| BP-B04 | Thử thanh toán trước xác minh | NCC-08 bị giữ theo thiết kế thanh toán |
| BP-B05 | Người đề nghị thử gỡ khóa | Không tự thực hiện được |
| BP-B06 | Sau xác minh 16/06 | Dùng TK08; giải phóng đúng phần thanh toán theo quyền |
| BP-B07 | Chạy lại đơn mới sau tiếp nhận và xác minh | Vẫn bị chặn theo quy tắc của bài |
| BP-B08 | Nhánh chỉ khóa IV-81, không có khóa đối tác | IV-81 bị giữ; IV-82 có thể được đề xuất khi đủ điều kiện |
| BP-B09 | Nhánh nháp 61 chiếc | Giữ nháp sai; chỉ bản đúng 60 được ghi; chặn bản trùng theo yêu cầu |
| BP-B10 | Hoàn tất và đề nghị ngừng dùng | Đối chiếu đơn, công nợ, thanh toán và lịch sử trước kết thúc |

Mỗi nhánh phải có mốc dữ liệu và kết quả riêng. Nếu cần reset, thực hiện theo quy ước đào tạo, không dùng kết quả nhánh sau làm bằng chứng cho trạng thái nhánh trước.

## 15. Hồ sơ kiểm tra và phân tách trách nhiệm

| Vai trò trong tình huống | Trách nhiệm |
|---|---|
| Người yêu cầu | Nộp đề nghị cùng hồ sơ; không tự xác minh hoặc gỡ khóa |
| Người xác minh | Kiểm tra DK08, tài khoản đề nghị, đầu mối đăng ký và bằng chứng |
| Trưởng mua | Duyệt trong phạm vi mua, đặc biệt tiếp nhận nốt PO-08 |
| Kế toán | Theo dõi hóa đơn, khóa thanh toán và công nợ theo phân quyền |
| Kiểm soát viên | Xác minh ngày 16/06 theo dữ kiện và kết luận về thay đổi ngân hàng |
| NV-LAP/NV-DUYET | Lập và duyệt lô giả lập PAY-08 theo phân công |
| Functional | Chuyển ma trận hành vi thành thiết kế, kiểm thử và đối chiếu xuyên MM/FI |
| Nhóm quyền hoặc vận hành | Hỗ trợ thực thi quyền, lịch sử và môi trường theo phân công |

Một hồ sơ thay đổi nên ghi BP/supplier, phạm vi M01/TM01, loại khóa, giá trị trước/sau, lý do HOLD-08, ngày, người thực hiện, người quyết định và chứng từ còn mở. Sau giải phóng, lưu rõ phần nào được mở, phần nào còn bị hạn chế.

Khi báo cáo, phân biệt đã đọc tài liệu, đã xem cấu hình và đã chạy thử. Không ghi PASS cho hành vi chỉ mới suy từ tài liệu hoặc từ nhãn khóa.

## 16. Bài tập tự đối chiếu

### Đề bài

Dùng đúng ca chính TM-08 và tách các nhánh thử. Một học viên đề xuất:

1. Gỡ mọi khóa NCC-08 để nhận 40 chiếc ngày 07/06, rồi để mở luôn vì đơn cũ đã được trưởng mua duyệt.
2. Xóa 40 chiếc còn lại để supplier không còn đơn mở vào ngày 05/06.
3. Chỉ khóa IV-81 là đủ bảo đảm IV-82 không được thanh toán trước xác minh ngân hàng.
4. ACK-08 đã nhận tệp nên đánh dấu phải trả NCC-08 bằng 0 ngay 09:00.
5. Dùng NCC-88 có cùng DK08 để đặt thêm 10 chiếc.
6. Công nợ đã hết thì xóa hồ sơ và các chứng từ để kết thúc bài.

Hãy sửa từng đề xuất và nêu ba mốc số lượng/công nợ quan trọng để kiểm tra.

### Gợi ý tự đối chiếu

**Mở khóa:** Phê duyệt tiếp nhận nốt PO-08 không phải mở mua mới. Cần cách xử lý được hỗ trợ, có phạm vi và kiểm thử; sau đó đơn mới 10 vẫn phải bị chặn. Khóa thanh toán vẫn độc lập đến xác minh 16/06.

**Đơn mở:** Tại mốc 05/06, phải giữ 40 chiếc còn mở và công nợ 6.000.000 đồng. Xóa phần còn lại làm sai dữ kiện và nghĩa vụ PO-08.

**Khóa riêng hóa đơn:** Trong nhánh không còn khóa đối tác, IV-82 vẫn có thể vào đề xuất nếu đủ điều kiện. Muốn giữ toàn bộ nghĩa vụ NCC-08 trước xác minh, phải kiểm tra phạm vi khóa thanh toán đúng thiết kế, không suy từ IV-81.

**ACK:** 09:00 chỉ là nhận tệp. Khi mất phản hồi P1 lúc 09:03, tra theo mã gốc. BK-81 lúc 09:10 là bằng chứng ghi nợ 10.000.000 cần được nối với hai hóa đơn và kết quả kế toán/clearing đúng một lần.

**Hồ sơ mới:** NCC-88 phải qua xác minh trước khi cấp mã; cùng DK08 không cho phép dùng nó để vượt hạn chế. Đối chiếu định danh và ngân hàng, giữ phân tách người yêu cầu/người xác minh/người phê duyệt.

**Kết thúc dữ liệu:** Giữ lịch sử và đối chiếu trước ngừng dùng. Số dư 0 không tự cho phép xóa BP, đơn mua hoặc hóa đơn. Các cơ chế khóa, cờ ngừng dùng và lưu trữ phải theo khả năng, phạm vi và quy ước đào tạo.

**Ba mốc:** Ngày 05/06 còn mở 40 chiếc và phải trả 6 triệu; sau GR-82/IV-82 tổng nhận 100, lượng còn mở 0 và phải trả 10 triệu; sau thanh toán giả lập và đối chiếu đúng P1, phải trả NCC-08 còn 0. Không cộng đơn mới bị chặn, nháp 61 hoặc nhánh NCC-09 vào những số này.

## 17. Tiêu chí hoàn thành

Bài đạt mục tiêu khi người học chỉ ra đúng phạm vi khóa mua ở M01, khóa thanh toán ở TM01 và khóa riêng khoản mục khi có; chứng minh PO-08 được hoàn tất mà không mở mua mới; giữ đúng công nợ và tài khoản TK08 theo kết quả xác minh; đối chiếu thanh toán trước khi ngừng dùng hồ sơ.

Kết quả cần có lịch sử quyết định, bằng chứng quyền, số chứng từ thực tế và trạng thái cuối của từng lớp. Một BP có nhãn “đã khóa” hoặc “ngừng hoạt động” chưa đủ thay cho các kiểm chứng nghiệp vụ đó.
