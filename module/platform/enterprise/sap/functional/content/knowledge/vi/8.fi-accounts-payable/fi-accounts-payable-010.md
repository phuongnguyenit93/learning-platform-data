# So sánh khóa thanh toán trên hồ sơ nhà cung cấp với khóa riêng một khoản mở trong đề xuất chi

Khóa thanh toán cấp nhà cung cấp và khóa riêng khoản mở khác nhau trước hết ở **phạm vi tác động**. Khi vấn đề thuộc thông tin thụ hưởng của cả nhà cung cấp, chỉ khóa một hóa đơn có thể để các khoản khác tiếp tục được đề xuất. Khi vấn đề chỉ thuộc một hóa đơn, khóa toàn nhà cung cấp có thể chặn cả các nghĩa vụ hợp lệ khác.

Người làm SAP Functional phải xác định đúng đối tượng, company code, loại khóa, nguyên nhân và đường thanh toán được kiểm soát. Sau đó, kiểm chứng bằng danh sách khoản mở, log đề xuất chi và các bước xử lý tiếp theo. Không kết luận khóa có hiệu lực chỉ vì một trường trên hồ sơ đã được lưu.

Bài học sử dụng **TM-08 — Từ đơn mua đến khóa sổ công ty thương mại**, nhánh công nợ và mô phỏng PAY-08. Các mã là dữ liệu học tập; chỉ dùng tệp giả lập trong môi trường thử, không đưa thông tin tài khoản thật vào bài. Nội dung mô tả cách kiểm thử SAP, không khẳng định đã chạy các ứng dụng hoặc đã gửi tiền thực tế.

Sau khi học, bạn có thể:

- Chọn phạm vi khóa phù hợp với lỗi nhà cung cấp hoặc lỗi một khoản mở.
- Phân biệt payment block, purchasing hold, posting block và trạng thái hóa đơn.
- Dự đoán sự khác biệt giữa IV-81 và IV-82 trong đề xuất chi.
- Kiểm chứng việc gỡ khóa đúng lớp và đúng thẩm quyền.
- Tách đề xuất, chứng từ thanh toán, tệp ngân hàng và kết quả sao kê.
- Đối chiếu số tiền, trạng thái và tham chiếu để tránh thanh toán trùng.

## 1. Xác định đối tượng của quyết định khóa

### 1.1. Khóa trên hồ sơ nhà cung cấp

Khóa thanh toán trên dữ liệu kế toán của supplier thường được xem trong ngữ cảnh **supplier/company code**. Mục tiêu là ngăn chương trình thanh toán trả các khoản của tài khoản bị khóa, theo ý nghĩa khóa áp dụng. Không mặc định một thao tác ở một company code đã chặn mọi công ty hoặc mọi hệ thống.

SAP mô tả payment program vẫn có thể xét/xử lý các open items nhưng không trả các khoản từ supplier account bị khóa. Vì vậy, khoản xuất hiện trong log/ngoại lệ không đồng nghĩa được đưa vào chi. [SAP Help: Blocking a Supplier/Vendor Account for Payments](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/1be9d353ca9f4408e10000000a174cb4.html).

Dùng phạm vi này khi nguyên nhân có thể ảnh hưởng mọi khoản chi tới supplier trong phạm vi: ví dụ thông tin nhận tiền đang cần xác minh. Bằng chứng cần nêu rõ supplier, company code, lý do, thời điểm và người chịu trách nhiệm.

### 1.2. Khóa riêng một khoản mở

Khóa trên một open item nhằm giữ riêng khoản đó khỏi thanh toán theo quy tắc khóa. Những khoản khác của cùng supplier vẫn cần được đánh giá theo điều kiện của chính chúng.

SAP phân biệt đặt block trên item với block trong master; các item bị block được thể hiện riêng trong xử lý proposal. Khả năng đổi khóa trong proposal phụ thuộc thuộc tính cấu hình của block reason. [SAP Help: Blocking Open Items](https://help.sap.com/docs/SAP_ERP/6211bf1accac4f2e813e7f8e5fc19e99/fa03c55368511d4be10000000a174cb4.html?version=6.18.latest).

Một hóa đơn có thể có nhiều dòng nguồn MM nhưng khoản phải trả FI cần được nhận diện bằng chứng từ/năm/dòng. Không gọi “khóa một dòng hàng” nếu thực tế thao tác khóa toàn khoản công nợ hoặc toàn invoice.

### 1.3. Bảng so sánh

| Tiêu chí | Payment block cấp supplier | Payment block riêng khoản mở |
|---|---|---|
| Đối tượng quyết định | Supplier và phạm vi kế toán đang xét | Một khoản hoặc tập khoản xác định |
| Lý do điển hình | Điều kiện nhận tiền của supplier chưa được xác minh | Ngoại lệ riêng của invoice/khoản công nợ |
| Tác động kỳ vọng trong automatic proposal | Không trả các khoản thuộc tài khoản bị khóa theo rule | Loại riêng khoản bị khóa; khoản khác còn được xét |
| Khoản mở cũ | Vẫn là nghĩa vụ cần theo dõi | Vẫn là nghĩa vụ của khoản bị khóa |
| Invoice mới hợp lệ | Cũng cần xét khóa supplier còn hiệu lực | Không tự bị khóa chỉ vì invoice khác đã khóa |
| Gỡ khóa | Cần giải quyết nguyên nhân cấp supplier | Cần giải quyết nguyên nhân của khoản đó |
| Kiểm chứng | Kiểm tra nhiều khoản cùng supplier, đúng company code | Đối chiếu khoản bị khóa và khoản đối chứng không khóa |

Hai lớp có thể cùng tồn tại. Gỡ khóa IV-81 không làm IV-81 được trả nếu khóa supplier vẫn còn. Gỡ khóa supplier không tự xóa mọi khóa riêng hóa đơn hoặc điều kiện nguồn khác.

## 2. Phân biệt payment block với các kiểm soát khác

| Kiểm soát | Câu hỏi nó xử lý | Không tự chứng minh |
|---|---|---|
| Purchasing hold/block | Có được mua mới hoặc thực hiện hoạt động mua trong phạm vi không? | Công nợ cũ đã bị chặn chi |
| Payment block | Khoản có được thanh toán qua đường bị kiểm soát không? | Đơn mua mới bị chặn hoặc invoice chưa ghi |
| Posting block | Có được ghi bút toán trong phạm vi bị khóa không? | Phù hợp để chỉ dừng chi mà vẫn ghi nghĩa vụ |
| Invoice draft/parked | Hóa đơn đã hoàn tất ghi sổ chưa? | Đã có khoản AP để chọn vào proposal |
| Payment proposal exception | Vì sao khoản không được chọn hoặc không đủ điều kiện? | Nguyên nhân nhất định là payment block |
| Bank rejection | Lệnh đã gửi bị xử lý thế nào? | Supplier đang bị block hoặc invoice gốc sai |
| Deletion/inactive flag | Cách ngừng dùng hồ sơ theo quy trình | Có thể xóa lịch sử hoặc nghĩa vụ chưa tất toán |

Ca TM-08 có yêu cầu tách các lớp này. Đình chỉ mua mới ngày 05/06 không hủy 40 chiếc còn mở của PO-08 và không xóa công nợ IV-81. Phê duyệt nhận nốt đơn cũ cũng không đồng nghĩa mở quyền đặt mới hoặc cho phép thanh toán.

Không dùng posting block quá rộng để thay payment block nếu kế toán vẫn phải tiếp nhận chứng từ hợp lệ và ghi nhận nghĩa vụ. Cách ánh xạ các quyết định nghiệp vụ vào SAP phải được thiết kế theo phiên bản, phạm vi và khả năng thực tế.

## 3. Cấu hình block reason và giới hạn của từng đường thanh toán

### 3.1. Không suy tính năng từ tên hoặc ký tự khóa

Một ký tự hoặc mô tả “Chờ xác minh” chưa đủ. Với block reason được chọn, đọc:

- Có hiệu lực với automatic payment path đang thử không?
- Có được thay trong payment proposal không?
- Hành vi với manual payment là gì?
- Ai được đặt/gỡ, có quy trình xác minh hoặc release riêng không?
- Khóa được lưu trên master, chứng từ hay dữ liệu của proposal?
- Có ý nghĩa đặc biệt do hệ thống dành riêng không?

Không tự gán một mã chuẩn như A, dấu * hoặc dấu + cho ý nghĩa nghiệp vụ mới chỉ vì dễ nhớ. Các mã có thể có chức năng riêng; dùng configuration help của đúng môi trường.

### 3.2. Khóa automatic không phải bảo đảm chặn mọi manual payment

Tài liệu trường PaymentBlockCode nêu: khả năng đổi trong proposal phụ thuộc block key; manual payment chịu điều kiện riêng, với khóa chứng từ cần thuộc tính chặn manual. Khóa master không tự có tác dụng chặn manual payment như automatic; có thể có cảnh báo theo cấu hình. Vì vậy phải kiểm thử riêng đường thanh toán thực tế. [SAP Help: AccountInformation — PaymentBlockCode](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3c916ef10fc240c9afc594b346ffaf77/cbf3a301ef27493c8c714bdf3541c8a6.html).

Kết luận vận hành nên cụ thể: “NCC-08 bị loại khỏi automatic proposal theo điều kiện ca” có bằng chứng rõ hơn “NCC-08 không thể được trả bằng bất kỳ cách nào”.

Nếu mục tiêu của TM-08 là không chi trước xác minh, thiết kế phải bao phủ quyền và quy trình manual payment, thao tác proposal, thông tin thụ hưởng và các lệnh đã gửi. Không dùng một giả định kỹ thuật chưa thử để tuyên bố kiểm soát đã hoàn chỉnh.

### 3.3. Quyền có nút sửa không thay cho thẩm quyền nghiệp vụ

Revise Payment Proposals cho phép đọc exceptions log, xem chi tiết và sửa các thông tin payment, kể cả block/unblock item trong các điều kiện phù hợp. Khả năng trên giao diện không tự là bằng chứng việc gỡ đã được phê duyệt. [SAP Help: Revise Payment Proposals](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/de567c542889063de10000000a441470.html?ai=true).

Trong TM-08:

- Người yêu cầu đổi tài khoản không được tự xác minh và tự gỡ.
- Trưởng mua phê duyệt nhận nốt PO-08 không thay vai trò xác minh thanh toán.
- NV-LAP lập lô và NV-DUYET kiểm tra/phê duyệt lô là hai vai trò khác.
- Gỡ một khóa kỹ thuật phải gắn với bằng chứng giải quyết đúng nguyên nhân.

Nếu hệ thống có dual control cho trường supplier được cấu hình nhạy cảm, cần kiểm tra trạng thái xác nhận riêng. SAP có cơ chế Confirm Supplier List để xác nhận/từ chối các thay đổi thuộc phạm vi nhạy cảm; chưa xác nhận có thể tiếp tục chặn payment run. Không coi việc ghi chú “đã gọi xác minh” thay được trạng thái kỹ thuật đó. [SAP Help: Confirm Supplier List](https://help.sap.com/docs/PRODUCT_ID/f86dc2eb1f8b48c880a7607213104b27/0947805f378b4dad85381f9fc2588abc.html).

## 4. Dữ kiện TM-08 dùng trong bài

### 4.1. Phạm vi

Công ty TM01, kho K01, tổ chức mua M01, tháng 06/2026, giờ Việt Nam. Ngày khóa sổ là **23:59 ngày 30/06/2026**. Ca chính dùng VND; thuế, chiết khấu và chênh lệch tỷ giá bằng 0. Phải trả ban đầu của ca bằng 0.

Dữ kiện liên quan:

| Ngày | Đối tượng | Sự kiện |
|---|---|---|
| 02/06 | PO-08 | Đặt 100 chiếc HH-08, giá 100.000 đồng/chiếc, tổng 10.000.000 |
| 04/06 | GR-81, IV-81 | Nhận 60 chiếc; chấp nhận invoice 6.000.000, chưa thanh toán |
| 05/06 | HOLD-08 | Dừng mua mới do yêu cầu đổi tài khoản; còn 40 chiếc PO-08 |
| Trước 07/06 | Đơn mới thử | Thử đặt thêm 10 chiếc NCC-08 tại M01 phải bị chặn theo rule mẫu |
| 07/06 | GR-82, IV-82 | Sau phê duyệt nhận tiếp đơn cũ, nhận 40 chiếc; invoice 4.000.000 |
| 15/06 | IN-08 | Invoice cước mua của VC-01, 1.000.000 |
| 16/06 | Xác minh | Kiểm soát viên xác minh qua đầu mối đã đăng ký; bác hồ sơ đổi ngân hàng |
| 18/06 | PAY-08 | Lô mô phỏng trả NCC-08 10.000.000 và VC-01 1.000.000 |

NCC-08 có mã đăng ký mẫu DK08 và tài khoản thử TK08, được bán HH-08 cho M01 đến 30/06. Hồ sơ mới NCC-88 có cùng DK08 nhưng khai tài khoản khác phải chuyển xác minh trước khi cấp mã; không tạo nó như cách đi vòng HOLD-08.

Tài khoản cũ đã xác minh tiếp tục được dùng sau ngày 16/06. Đề không cho số tài khoản thật và không cần bổ sung số thật.

### 4.2. Ba quyết định cần được giữ độc lập

| Quyết định | Kết quả của ca |
|---|---|
| Mua mới | Giữ chặn đơn mới của NCC-08 tại M01 |
| Nhận nốt PO-08 | Trưởng mua duyệt 40 chiếc còn lại, không mở quyền đặt mới |
| Thanh toán | Kế toán giữ khóa độc lập tới khi xác minh hoàn tất ngày 16/06 |

Tại thời điểm 05/06 sau IV-81, nghĩa vụ vẫn Có 6.000.000. Sau IV-82, trước thanh toán, nghĩa vụ NCC-08 là Có 10.000.000. Khóa thanh toán không làm số dư trở về 0.

Hồ sơ thanh toán và số invoice là định danh nghiệp vụ của bài. Khi thực hiện trên SAP, phải ghi mapping sang supplier/BP, company code và chứng từ FI đầy đủ; không tự giả định IV-81 chính là số FI do hệ thống cấp.

### 4.3. Hai nhánh thử được đặt lại dữ liệu

**Nhánh hồ sơ supplier:** có khóa thanh toán cấp NCC-08 trong phạm vi TM01 đang kiểm thử.

**Nhánh khoản mở:** không còn khóa cấp supplier và chỉ đặt khóa riêng khoản IV-81. IV-82 không có ngoại lệ riêng trong nhánh này.

Không cộng hai nhánh thành một kết quả. Khi có cả khóa supplier lẫn khóa IV-81 thì phải theo bảng kiểm tra kết hợp ở phần sau, không lấy kết quả nhánh chỉ-item để dự đoán.

Đề không cung cấp payment term hoặc ngày đến hạn của IV-81/IV-82. Vì vậy, để cô lập tác động block trong proposal, người kiểm thử phải chứng minh các điều kiện chọn còn lại đã phù hợp: ngày chạy, hạn, phương thức, dữ liệu ngân hàng, phạm vi supplier và trạng thái khoản. Không bịa ngày đến hạn để kết luận invoice vắng mặt chỉ do khóa.

## 5. So sánh IV-81 và IV-82 trong đề xuất chi

### 5.1. Chuẩn bị ca đối chứng

Dùng đúng PO-08, NCC-08 và hai invoice:

```text
IV-81 = 60 × 100.000 = 6.000.000 VND
IV-82 = 40 × 100.000 = 4.000.000 VND
Tổng NCC-08 = 10.000.000 VND
```

Trước khi chạy proposal, đọc một lần mới để xác nhận cả hai invoice đã ghi, còn mở, chưa có payment/clearing làm giảm số nợ và chưa bị một lần xử lý khác giữ. Ghi trạng thái từng lớp block và thông số lần chạy.

Một hồ sơ ca có thể dùng nhãn RUN-TEST-A để quản lý trong bài, nhưng cần lưu run date/identification thực tế do hệ thống sử dụng. Không đặt lại hoặc xóa proposal đang có tác động vận hành chỉ để làm ca thuận tiện; thử ở môi trường riêng và theo quy trình được phép.

### 5.2. Nhánh A: khóa thanh toán cấp NCC-08

Khi khóa cấp NCC-08/TM01 còn hiệu lực cho automatic payment path và các điều kiện khác phù hợp:

| Khoản | Số tiền | Kết quả cần kiểm chứng |
|---|---:|---|
| IV-81 | 6.000.000 | Không được chi vì supplier bị khóa trong phạm vi |
| IV-82 | 4.000.000 | Không được chi vì cùng supplier bị khóa |
| Tổng có thể đưa vào chi của NCC-08 trong ca | 0 | Có log/ngoại lệ hoặc dấu vết lựa chọn giải thích |

“Không được chi” không bắt buộc đồng nghĩa không có bất kỳ dòng nào trong proposal UI. Một khóa có thể đưa khoản vào exception list hoặc bỏ qua theo rule. Lưu đúng log và kết quả thực tế, không chọn một hình thức hiển thị làm quy tắc chung.

Các khoản vẫn còn mở:

```text
AP NCC-08 = Có 6.000.000 + Có 4.000.000 = Có 10.000.000
Tác động tiền của việc chỉ đặt khóa = 0
```

Gỡ block riêng IV-81 trong khi supplier block còn cũng không cho phép chi IV-81 theo nhánh này. Nguyên nhân cấp supplier chưa được giải quyết.

### 5.3. Nhánh B: chỉ khóa IV-81

Đặt lại trạng thái thử để không có khóa supplier. Giữ block riêng IV-81 và xác nhận IV-82 không bị khóa ở lớp khác.

| Khoản | Số tiền | Kết quả kỳ vọng khi các điều kiện chọn khác đều đạt |
|---|---:|---|
| IV-81 | 6.000.000 | Bị giữ khỏi chi do khóa riêng |
| IV-82 | 4.000.000 | Có thể được đề xuất |
| Tổng NCC-08 có thể được đề xuất trong nhánh | 4.000.000 | Không cộng IV-81 vào số đề xuất chi |

Đây là điểm đối chứng chính của đề bài: **khóa một khoản không tự chặn tất cả khoản cùng đối tác**.

Nếu IV-82 không được đề xuất, kiểm tra reason trong log: có thể chưa đến hạn, phương thức không phù hợp, dữ liệu nhận tiền chưa được xác nhận, phạm vi run khác hoặc còn một block khác. Đừng kết luận item block IV-81 đã lan sang IV-82 chỉ từ tổng bằng 0.

Ở thời điểm mới tạo proposal, AP của NCC-08 vẫn là Có 10.000.000 vì proposal chưa tự làm phát sinh thanh toán. Nếu sau đó thực hiện riêng IV-82 4.000.000 và clearing đúng, phần còn mở NCC-08 mới còn IV-81 6.000.000; đó là bước sau, không phải tác động của thao tác khóa.

### 5.4. Bảng kết hợp các lớp

Giả sử hai invoice đều đáp ứng điều kiện chọn ngoài block:

| Supplier block | IV-81 block | IV-82 block | Tổng NCC-08 có thể được đề xuất |
|---|---|---|---:|
| Có hiệu lực | Không | Không | 0 |
| Có hiệu lực | Có | Không | 0 |
| Có hiệu lực | Không | Có | 0 |
| Không | Có | Không | 4.000.000 |
| Không | Không | Có | 6.000.000 |
| Không | Không | Không | 10.000.000 |

Đây là ma trận kỳ vọng của ca theo phạm vi đã chốt, không phải chứng minh mọi cấu hình SAP hoặc mọi kiểu block key đều có hành vi hiển thị giống nhau.

Cần hai phép thử gỡ khóa riêng:

1. Gỡ item block IV-81 nhưng supplier block còn: tổng vẫn 0.
2. Gỡ supplier block nhưng item block IV-81 còn: tổng có thể 4.000.000.

Hai kết quả giúp phát hiện việc người vận hành đã gỡ đúng lớp hay chỉ thay một trường không phải nguyên nhân cuối cùng.

## 6. Dữ liệu mua hàng và hóa đơn không bị xóa khi khóa chi

### 6.1. HOLD-08 không hủy PO-08

Theo quy tắc TM-08, tại 05/06:

```text
PO-08 đã đặt: 100 chiếc
GR-81 đã nhận: 60 chiếc
Số còn mở: 40 chiếc
IV-81 đã ghi: 6.000.000 VND chưa thanh toán
```

Thử đặt thêm 10 chiếc tại M01 phải bị chặn. Trưởng mua duyệt tiếp nhận 40 chiếc cũ ngày 07/06, nhưng không mở quyền mua mới.

Phải kiểm tra ba kết quả bằng ba loại bằng chứng:

- Lỗi hoặc trạng thái ngăn đơn mới.
- PO-08 còn đúng 40 trước khi nhận và được hoàn tất đúng phần đã duyệt.
- Công nợ 6.000.000 vẫn có trước IV-82, rồi tăng thành 10.000.000 khi invoice đợt hai hợp lệ được ghi.

Không dùng số nhận hàng làm bằng chứng payment block đã được gỡ. Không dùng quyền nhận nốt đơn cũ làm lý do đổi thông tin thụ hưởng.

### 6.2. Nhánh invoice 61 chiếc là dữ liệu thử riêng

Trong nhánh IV-81, dung sai số lượng bằng 0, đơn giá đúng 100.000 đồng. Bản nháp 61 chiếc vượt số nhận 60:

```text
Số lượng vượt = 61 − 60 = 1 chiếc
Giá trị vượt = 1 × 100.000 = 100.000 VND
Giá trị bản nháp sai = 6.100.000 VND
Giá trị invoice đúng = 6.000.000 VND
```

Theo bài, giữ bản nháp sai chờ xử lý; chỉ ghi bản đúng 60 chiếc. Không thêm bản sai 6.100.000 vào số AP hoặc proposal của ca chính.

Cần phân biệt:

- Một invoice nháp chưa ghi: chưa có khoản AP đã ghi từ bản đó để khóa trong proposal.
- Một khoản AP đã ghi nhưng bị block riêng: vẫn là nghĩa vụ trong sổ phụ, được giữ khỏi chi theo block.
- Một invoice logistics đã post nhưng bị block do variance: cần đọc nguyên nhân và xử lý ở đúng quy trình nguồn.

SAP có Release Blocked Invoices để xem và xử lý các lý do block như variance hoặc manual block trong phạm vi được hỗ trợ. Không chỉ bỏ block FI trong proposal rồi coi ngoại lệ logistics đã được giải quyết. [SAP Help: Release Blocked Invoices](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/74497657a11a0522e10000000a44147b.html).

Quy tắc mẫu chặn invoice trùng cùng supplier, số invoice và giá trị phải được kiểm thử riêng. Payment block không thay kiểm soát trùng invoice. Tạo một bản invoice khác để đi vòng block có thể làm phát sinh hai khoản AP dù mỗi chứng từ FI mang số khác nhau.

### 6.3. Hồ sơ cùng mã đăng ký cần được xác minh

NCC-88 có cùng DK08 nhưng khai tài khoản khác không được cấp mã để dùng thay NCC-08 khi chưa xác minh. Việc lập supplier mới có thể khiến một payment block cũ không còn bao phủ đối tượng mới, trong khi rủi ro nghiệp vụ chưa được giải quyết.

Đề đã yêu cầu tách người yêu cầu, người xác minh và trưởng mua phê duyệt. Dùng đúng phân công đó để lưu quyết định. Không tự phát sinh một ngoại lệ “mua gấp nên dùng mã khác”.

Nhánh nhu cầu mới 10 chiếc chuyển NCC-09 là nhánh độc lập và chỉ sau khi xác nhận chưa có đơn thay thế. Nó không cộng thêm 10 chiếc hoặc invoice vào PO-08 của ca chính, cũng không làm thay đổi nghĩa vụ IV-81/IV-82 đã ghi.

## 7. Đọc proposal bằng bằng chứng trước và sau khóa

### 7.1. Tập trường cần lưu

| Nhóm | Nội dung cần ghi |
|---|---|
| Phạm vi | Hệ thống, release, company code gửi/trả, supplier |
| Khoản mở | Invoice nguồn, FI document/fiscal year/item, số tiền, currency |
| Điều kiện chọn | Due date, payment method, ngày chạy và tiêu chí liên quan |
| Supplier block | Giá trị, lý do, phạm vi, người và thời điểm |
| Item block | Giá trị, lý do, nguồn block và thời điểm |
| Proposal | Run date/identification, thời điểm tạo, payment/exception |
| Kết quả | Khoản được đề xuất, khoản không được chọn, log giải thích |
| Quyết định | Người xác minh/phê duyệt, chứng cứ và điều kiện release |
| Bước sau | Payment document, clearing, payment medium và bank status nếu đã có |

Manage Supplier Line Items hỗ trợ tìm khoản theo nhiều tiêu chí và đặt/gỡ payment block trong phạm vi khả dụng. Khi phân tích đối tượng FI, dùng khóa khoản mục thực tế thay vì chỉ tên supplier hoặc invoice reference. [SAP Help: Manage Supplier Line Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/86248754a0cd9d62e10000000a445394.html?q=manage+outgoing+checks).

Để đối chiếu G/L hoặc nguồn MM, mở thêm ứng dụng/chứng từ tương ứng. Supplier line item view phục vụ góc nhìn vận hành tài chính; đừng giả định mọi chi tiết G/L hoặc dòng PO đều có quan hệ một-một để hiện cùng bảng.

### 7.2. Chứng minh nguyên nhân, không chỉ đếm tổng

Có hai phép kiểm tra bổ sung nhau:

**Kiểm tra cùng invoice trước/sau một thay đổi:** giữ nguyên thông số khác và so log khi block thay đổi.

**Kiểm tra hai invoice khác nhau cùng supplier:** một khoản có item block, một khoản không, cả hai cùng đáp ứng tiêu chí chọn khác.

Nếu vừa đổi term, bank data, ngày chạy và block thì sự khác biệt tổng không còn chỉ chứng minh tác động của block. Lưu các thay đổi đã thực hiện và chọn lại phép thử có điều kiện rõ.

### 7.3. Thay master sau khi đã tạo proposal

Một proposal được tạo lúc trước là bằng chứng của lần xử lý đó. Không suy proposal cũ tự cập nhật đầy đủ khi master hoặc item thay đổi sau đó.

Khi có thay đổi HOLD-08, release ngày 16/06 hoặc thông tin nhận tiền, cần:

1. Xác định trạng thái thật của lần chạy đang có: mới proposal, đã ghi payment hay đã gửi tệp.
2. Kiểm tra khoản nào đã được giữ/chọn bởi lần chạy đó.
3. Dùng cách sửa hoặc tạo lại proposal được hỗ trợ theo quy trình dự án.
4. Đọc lại log và giá trị nhận tiền thực tế trước khi phê duyệt bước sau.
5. Giữ liên kết giữa phiên bản trước/sau để tránh cùng khoản xuất hiện trong hai lần chi.

Không đưa hướng dẫn “xóa proposal và chạy lại” thành thao tác mặc định nếu chưa biết payment đã đi tới đâu. Sau khi có payment hoặc lệnh gửi ngân hàng, phải xử lý trạng thái tương ứng, không còn chỉ là sửa bảng đề xuất.

### 7.4. Gỡ khóa không tự chứng minh đã trả

Chuỗi kiểm chứng cần phân biệt:

```text
Đã giải quyết nguyên nhân
→ trạng thái block/confirmation đã phù hợp
→ proposal xét khoản đúng
→ payment được phê duyệt và ghi đúng bước
→ phương tiện/lệnh gửi đúng
→ ngân hàng có kết quả
→ AP, clearing và tiền được đối chiếu
```

Mỗi mũi tên cần bằng chứng riêng. Một khoản được đưa vào proposal chưa làm giảm AP; một tệp ACK cũng chưa chứng minh tiền đã bị ghi nợ.

## 8. Gỡ đúng khóa sau xác minh ngày 16/06

Trong TM-08, kiểm soát viên xác minh qua đầu mối đã đăng ký. Hồ sơ đổi ngân hàng bị bác; tiếp tục tài khoản cũ đã xác minh.

Điều kiện nghiệp vụ để xử lý payment block:

- Quyết định bác thay đổi và chứng cứ xác minh đã được ghi.
- Tài khoản thử cũ TK08 được đối chiếu trong dữ liệu nhận tiền của ca.
- Người được giao quyền xử lý trạng thái không phải người đề nghị tự gỡ.
- Nếu có cơ chế sensitive-field confirmation hoặc workflow, trạng thái đó được kiểm tra riêng.
- Các item block riêng vẫn được đánh giá theo nguyên nhân của chúng.
- Quyền mua mới vẫn chặn theo HOLD-08; release thanh toán không mở M01 cho đơn mới.

Bác yêu cầu thay đổi không có nghĩa mọi màn hình hoặc proposal đã dùng thông tin mới tự quay về giá trị cũ. Phải đọc lại giá trị thực tế cần dùng. Tài liệu dual control của SAP lưu ý trạng thái chưa xác nhận không tự khôi phục các trường đã đổi; do đó cần kiểm chứng nội dung cùng trạng thái. [Confirm Supplier List](https://help.sap.com/docs/PRODUCT_ID/f86dc2eb1f8b48c880a7607213104b27/0947805f378b4dad85381f9fc2588abc.html).

Trong nhánh chính PAY-08, P1 ngày 18/06 được lập để trả cả IV-81 và IV-82 tổng 10.000.000 theo dữ kiện. Điều này không cho phép mang khóa riêng IV-81 từ nhánh đối chứng sang rồi tự bỏ qua nó. Trước P1 phải đọc trạng thái hợp lệ của chính nhánh thực hiện.

Sau khi PO-08 hoàn tất, đối chiếu các nghĩa vụ và lịch sử trước khi ngừng dùng hồ sơ. Không xóa chứng từ hoặc tạo lại supplier để làm sạch số dư. Quyền bán HH-08 cho M01 đến 30/06 không phải giấy phép tiếp tục mua mới sau quyết định đình chỉ.

## 9. PAY-08: kiểm tra từ đề xuất tới kết quả ngân hàng mô phỏng

### 9.1. Phạm vi lô được duyệt

Ngày 18/06, sau bước xác minh của ca:

| Lệnh | Thụ hưởng | Invoice | Số tiền |
|---|---|---|---:|
| P1 | NCC-08 | IV-81 + IV-82 | 10.000.000 VND |
| P2 | VC-01 | IN-08 | 1.000.000 VND |
| Tổng PAY-08 | | | 11.000.000 VND |

NV-LAP lập lô. NV-DUYET kiểm tra tổng và phê duyệt trước khi gửi. Mẫu dòng có mã lô, mã lệnh, người thụ hưởng, hóa đơn, số tiền, tiền tệ và tham chiếu gốc; chỉ dùng mã thử.

Không thêm VC-02 vào PAY-08. Ca vận tải giao khách có nghĩa vụ VC-02 riêng 1.100.000 sau điều chỉnh, chưa chi. Số đòi 1.150.000 do lặp phụ phí không phải giá trị được chấp nhận.

### 9.2. ACK không đồng nghĩa thanh toán thành công

| Giờ ngày 18/06 | Sự kiện | Kết luận được phép |
|---|---|---|
| 09:00 | ACK-08 nhận tệp | Hai dòng còn chờ kết quả |
| 09:03 | P1 mất phản hồi; P2 bị trả vì sai mã thụ hưởng | P1 chưa rõ kết quả; P2 cần xử lý riêng; IN-08 còn mở |
| 09:10 | BK-81 ghi nợ 10.000.000 cho P1 | Có bằng chứng ngân hàng mô phỏng cho P1; đối chiếu hai invoice đúng một lần |
| 10:00 | Sửa mã VC-01, duyệt PAY-08R chỉ P2R tham chiếu P2 | Giữ lịch sử từ chối và quan hệ lệnh thay thế |
| 10:15 | BK-82 ghi nợ 1.000.000 cho P2R; cùng thông báo được gửi lại | Chỉ một kết quả duy nhất cho BK-82, không ghi nợ hai lần |

Tại 09:03, không gửi lại toàn bộ PAY-08. Nếu P1 thực tế đã được thực hiện, việc gửi lại có thể tạo một lệnh tiền thứ hai. Tra cứu P1 theo mã gốc, kiểm tra log và kết quả ngân hàng để xác định.

P2 bị trả không phải lý do tạo thêm IN-08. Khoản phải trả xuất phát từ invoice đã có; lỗi mã thụ hưởng thuộc dòng thanh toán.

### 9.3. Phân biệt mất phản hồi với payment block

| Hiện tượng | Đối tượng đang gặp vấn đề | Bằng chứng cần dùng |
|---|---|---|
| Supplier block | Quyết định giữ chi trong phạm vi supplier | Master/block reason, confirmation và proposal log |
| Item block | Quyết định giữ riêng khoản mở | FI item/source block và log |
| P1 mất phản hồi | Trạng thái thông điệp/lệnh chưa rõ | ID P1, trạng thái xử lý và BK-81 |
| P2 bị từ chối | Nội dung/lệnh ngân hàng sai mã thụ hưởng | Reject record và dữ liệu P2/P2R |
| BK-82 gửi lại | Sự kiện kết quả bị lặp | Định danh thông báo/sao kê và dấu vết đã xử lý |

Gỡ payment block không sửa lỗi mã thụ hưởng. Gửi lại lệnh không chứng minh đã giải quyết block nguồn. Các lớp phải được xử lý riêng nhưng liên kết cùng chuỗi chứng từ.

### 9.4. AP không được tất toán sai vì một ACK

Tùy quy trình SAP được dùng, payment document và clearing có thể xuất hiện ở bước khác với thời điểm ngân hàng báo kết quả. Vì bài không chỉ định cách tích hợp kế toán cụ thể, không giả định mọi hệ thống chờ BK-81 mới ghi payment hoặc tự mở lại khoản chỉ khi nhận rejection.

Kết quả cần chứng minh theo TM-08:

- Tại tình huống P2 bị trả, IN-08 còn mở theo quy tắc mẫu.
- Nếu một payment/clearing đã được ghi trước khi biết reject, cần quy trình xử lý trạng thái/đảo hoặc mở lại phù hợp để đạt đúng kết quả đó.
- P2R chỉ xử lý cùng nghĩa vụ IN-08, không tạo nghĩa vụ thứ hai.
- Sau kết quả BK-82, kiểm tra AP và clearing thực tế đã phản ánh khoản chi duy nhất đúng 1.000.000.
- NCC-08 được đối chiếu đúng hai invoice và một lần ghi nợ 10.000.000 của P1.

Không sửa trực tiếp bảng kỹ thuật hoặc bấm ghi lại invoice để ép số dư về kỳ vọng.

### 9.5. Đối chiếu số tiền cuối nhánh ngân hàng

```text
BK-81 duy nhất: 10.000.000
BK-82 duy nhất: 1.000.000
Tổng tiền chi mô phỏng duy nhất: 11.000.000 VND
```

Bảng nghĩa vụ liên quan trước chi:

```text
NCC-08: IV-81 6.000.000 + IV-82 4.000.000 = 10.000.000
VC-01: IN-08 = 1.000.000
Tổng: 11.000.000
```

Đối chiếu cuối ca chính đến 23:59 ngày 30/06:

| Supplier | Công nợ cuối kỳ theo TM-08 | Giải thích |
|---|---:|---|
| NCC-08 | 0 | Hai invoice được trả đúng một lần qua P1 |
| VC-01 | 0 | IN-08 được trả qua P2R sau khi P2 bị từ chối |
| VC-02 | Có 1.100.000 | Cước bán đã điều chỉnh và chấp nhận, chưa chi |

Không gọi công nợ VC-02 là lỗi khóa NCC-08 hoặc dòng thất bại của PAY-08. Đây là nghĩa vụ khác ngoài hai lệnh mẫu.

Các số phải thu KH-08, tồn HH-08 và doanh thu không dùng để bù trực tiếp công nợ supplier của PAY-08. Nhánh thuế giả lập, IC-08 và biến thể vốn lưu động cũng không cộng vào bảng này.

## 10. Quy trình kiểm thử end-to-end trong môi trường thử

### Bước 1: Ghi bản đồ đối tượng

Lưu mapping:

```text
TM01 → company code thực tế
M01 → purchasing organization thực tế
NCC-08 → supplier/BP thực tế
PO-08 → purchase order
IV-81, IV-82 → invoice nguồn và FI document/fiscal year/item
HOLD-08 → quyết định, phạm vi mua và phạm vi thanh toán
PAY-08/P1/P2/P2R → định danh lô/lệnh và quan hệ chứng từ
BK-81/BK-82 → kết quả mô phỏng duy nhất
```

Không suy một mã nghiệp vụ tự có sẵn trong SAP. Nếu mới đọc tài liệu, ghi “chưa chạy”; nếu đã cấu hình/test, ghi rõ phiên bản, thời điểm, ứng dụng và bằng chứng của bước đã thực hiện.

### Bước 2: Đọc trạng thái ban đầu

Xác nhận số lượng đã nhận, phần PO còn mở, invoice đã ghi và số AP. Phân biệt bản nháp 61 chiếc với bản đúng đã ghi. Ghi các block hiện tại và trạng thái confirmation liên quan.

### Bước 3: Kiểm thử khóa supplier

Đặt khóa đúng phạm vi theo thiết kế được phép, tạo proposal với điều kiện chọn đã kiểm chứng, rồi lưu:

- IV-81/IV-82 không được chi.
- Lý do tương ứng trong log.
- AP vẫn còn 10.000.000 trước thanh toán.
- Không có payment/bank effect từ việc chỉ đặt khóa.

### Bước 4: Đặt lại dữ liệu và kiểm thử khóa item

Bảo đảm nhánh không có supplier block. Giữ block riêng IV-81, đọc log của cả hai khoản. Kỳ vọng IV-82 có thể được đề xuất 4.000.000 nếu điều kiện khác đạt.

Thử gỡ một lớp trong khi lớp kia vẫn còn, dùng bảng kết hợp để xác nhận phạm vi. Không cùng lúc đổi ngân hàng, term hoặc ngày để làm kết quả mất khả năng đối chứng.

### Bước 5: Kiểm thử thẩm quyền và nguồn block

Người đề nghị không được tự giải phóng theo yêu cầu mẫu. Kiểm tra quyền thực tế và cách workflow/confirmation đang được triển khai.

Với block từ invoice verification, xác định nguồn và quy trình release. Nếu có thay đổi từ proposal, kiểm tra hiệu lực ở run đang dùng và trạng thái gốc sau thao tác. Không mặc định mọi gỡ khóa chỉ ảnh hưởng run hoặc đều sửa ngược chứng từ.

### Bước 6: Xác minh và chuẩn bị lô chính

Theo mốc 16/06, giữ tài khoản thử cũ đã xác minh. Đọc lại thông tin thụ hưởng dùng trong proposal/lệnh ngày 18/06, không chỉ master hiện tại.

Đối chiếu P1 10.000.000 và P2 1.000.000, tổng 11.000.000; NV-DUYET kiểm tra trước gửi tệp giả lập. Nhánh chính không mang trạng thái block từ bài thử độc lập nếu dữ kiện PAY-08 yêu cầu hai nghĩa vụ đã sẵn sàng.

### Bước 7: Xử lý từng kết quả ngân hàng

Giữ ACK là “đã nhận tệp”. Tra cứu P1 sau mất phản hồi. P2 bị từ chối được sửa bằng P2R có tham chiếu P2 trong PAY-08R; không gửi lại P1, không lập invoice mới.

BK-82 lặp được nhận diện và không tạo thêm dòng tiền hoặc payment kế toán. Lưu lịch sử sự kiện đủ để giải thích vì sao hai thông báo không phải hai lần chi.

### Bước 8: Đọc kết quả và đối chiếu

Kiểm tra AP theo supplier, FI payment/clearing, bank clearing và kết quả sao kê mô phỏng. Đọc đúng ngày/kỳ, loại tiền và số dư đầu của phạm vi. Dùng nhóm chứng từ liên quan, không cộng supplier với reconciliation account như hai khoản nợ.

Cuối cùng, xác nhận các số kiểm soát: NCC-08/VC-01 zero, VC-02 còn Có 1.100.000 và hai dòng ngân hàng duy nhất tổng 11.000.000.

## 11. Ma trận kiểm thử so sánh khóa

| Mã ca học tập | Điều kiện | Kết quả cần chứng minh |
|---|---|---|
| K1 | Chỉ supplier block NCC-08/TM01 | Không chi IV-81/IV-82; tổng NCC-08 đề xuất chi 0 |
| K2 | Chỉ item block IV-81 | IV-81 giữ; IV-82 có thể đề xuất 4 triệu khi điều kiện khác đạt |
| K3 | Có cả hai, gỡ item IV-81 | Supplier block vẫn ngăn cả hai |
| K4 | Có cả hai, gỡ supplier | IV-81 còn giữ; IV-82 có thể đề xuất |
| K5 | Gỡ supplier sau xác minh | Item/source/confirmation riêng vẫn được kiểm tra |
| K6 | Thử đổi block trong proposal | Kết quả phù hợp thuộc tính key và quyền; có log/giá trị đọc lại |
| K7 | Thử manual path trong test | Xác định đúng phạm vi kiểm soát, không suy từ automatic |
| K8 | HOLD-08, thử đơn mới 10 chiếc | Bị chặn; PO-08 còn 40 và AP cũ không mất |
| K9 | Nhận nốt PO-08 đã được duyệt | Nhận đúng 40, không mở quyền đơn mới, payment hold độc lập |
| K10 | Nháp IV-81 61 chiếc | Giữ nháp sai; chỉ ghi đúng 60, không có thêm AP 6,1 triệu |
| K11 | P1 mất phản hồi | Tra mã gốc; BK-81 duy nhất, không chi P1 lần hai |
| K12 | P2 từ chối, BK-82 lặp | Chỉ P2R, chỉ một chi 1 triệu, giữ lịch sử reject |

Mỗi ca phải đặt lại đúng dữ liệu hoặc có thiết kế cô lập. Không đưa số tiền của K2 sau khi giả sử đã chi riêng IV-82 vào tổng P1 10 triệu của ca chính.

Bài kiểm chứng không cần lệnh ngân hàng thật. Tất cả thao tác tiền trong PAY-08 là mô phỏng theo yêu cầu, dùng đúng mã và tệp thử.

## 12. Chẩn đoán khi kết quả proposal không như dự kiến

| Hiện tượng | Kiểm tra tiếp | Không nên làm |
|---|---|---|
| Item không block nhưng không có trong payment | Supplier block, confirmation, hạn/phương thức, phạm vi run và log | Tự gỡ mọi loại khóa |
| Chỉ khóa IV-81 nhưng IV-82 cũng vắng | Những điều kiện chọn độc lập của IV-82 | Kết luận item block lan toàn supplier |
| Gỡ supplier nhưng IV-81 còn bị giữ | Item/source block và trạng thái invoice | Đổi supplier hoặc tạo invoice khác |
| Khóa supplier nhưng manual path vẫn đi được | Ý nghĩa key, loại đường xử lý, quyền và cảnh báo | Tuyên bố block hoàn chỉnh chỉ vì automatic đúng |
| Proposal cũ còn dữ liệu nhận tiền cũ | Thời điểm tạo và cơ chế sửa/refresh được hỗ trợ | Suy master hiện tại đã thay mọi lệnh trước |
| Invoice đã post nhưng bị block do variance | Nguồn logistics và quyết định release | Chỉ bỏ khóa FI để đi vòng ngoại lệ |
| P1 không có phản hồi | ID lệnh và kết quả ngân hàng mô phỏng | Gửi lại toàn PAY-08 |
| P2 bị trả nhưng thấy clearing kế toán | Chuỗi payment/rejection và quy trình mở lại/đảo | Lập thêm IN-08 |
| BK-82 lặp | ID thông báo và xử lý đã tồn tại | Ghi thêm 1 triệu dòng tiền |
| Tổng AP còn 1,1 triệu | VC-02 và phạm vi chưa chi | Quy thành thất bại PAY-08 |

Kết quả vắng trên màn hình cũng có thể do bộ lọc hoặc khoảng ngày hiển thị proposal. Đọc run identifier và trạng thái thực tế; không chỉ dựa một tổng ở dashboard.

Khi đối tượng có nhiều công ty hoặc alternative payee, kiểm tra cả đối tượng thụ hưởng được dùng và phạm vi khóa tương ứng. Không suy một khóa của supplier gốc đã bao phủ mọi quan hệ nhận tiền chưa được đọc.

## 13. Bằng chứng để bàn giao

Một phiếu gọn cần có:

```text
Mã ca / nhánh: TM-08, supplier hoặc item
Môi trường / release / thời điểm:
Supplier/BP và company code:
Purchasing organization khi liên quan:
Invoice nguồn và FI document/fiscal year/item:
Số tiền/currency và trạng thái khoản mở:
Khóa supplier: key, reason, phạm vi, thời điểm:
Khóa item/source: key, reason, trạng thái:
Confirmation/workflow liên quan:
Thông số/run identifier của proposal:
Khoản được đề xuất / không được chọn:
Log giải thích:
Quyết định xác minh/release và người chịu trách nhiệm:
Payment/lệnh/file/sao kê nếu bước đó đã chạy:
Kết quả AP/G/L và dòng tiền duy nhất:
Ngoại lệ còn lại:
```

Một kết luận đủ rõ:

> Nhánh chỉ-item giữ IV-81 6 triệu, không có supplier block trong TM01. IV-82 4 triệu đáp ứng các tiêu chí chọn khác và được đề xuất. AP vẫn 10 triệu vì chưa chạy payment. Kết quả này không xác nhận manual payment bị chặn hoặc hồ sơ ngân hàng đã được phép thay.

Đối với PAY-08:

> P1 được đối chiếu với BK-81 duy nhất 10 triệu. P2 bị từ chối, IN-08 còn mở theo nhánh; P2R thay P2 trong PAY-08R, BK-82 duy nhất 1 triệu dù thông báo lặp. Cuối ca NCC-08 và VC-01 hết nợ, VC-02 còn 1,1 triệu chưa chi.

Nếu chưa thực hiện, dùng các kết quả này làm **kỳ vọng kiểm thử**, không ghi “PASS đã chạy”. Bằng chứng đọc tài liệu và bằng chứng hệ thống phải được phân biệt.

## 14. Bài tập tự thực hành TM-08

Các bài theo nhánh được nêu. Không cộng các nhánh độc lập hoặc sửa dữ kiện ca chính.

### Bài 1: Chỉ khóa IV-81

Không có supplier block; IV-81 6 triệu bị khóa, IV-82 4 triệu không khóa. Các điều kiện chọn khác đã được xác nhận.

Tổng NCC-08 có thể được đề xuất là bao nhiêu? AP ngay sau tạo proposal là bao nhiêu? Khi kết luận, cần nêu giới hạn gì?

### Bài 2: Gỡ sai lớp

NCC-08 có supplier block và IV-81 có item block. Nhân viên gỡ item block IV-81 nhưng supplier block vẫn còn.

IV-81/IV-82 có được chi theo automatic path của ca không? Có nên mở cả quyền mua mới tại M01 để “đồng bộ trạng thái” không?

### Bài 3: Nhận nốt đơn cũ

Tại HOLD-08, đã nhận 60/100 chiếc và AP IV-81 6 triệu. Trưởng mua duyệt nhận 40 còn lại, không cho mua mới.

Nêu ba kết quả cần giữ độc lập sau khi nhận đợt hai và ghi IV-82. Số nợ NCC-08 trước thanh toán là bao nhiêu?

### Bài 4: Bản nháp 61 chiếc

Theo nhánh thử, nhận 60, tolerance số lượng 0 và giá 100.000/chiếc. Bản nháp khai 61.

Tính phần vượt và giá trị bản nháp. Vì sao không thể coi nó như một open item đã ghi 6,1 triệu trong proposal của ca chính? Kiểm soát trùng invoice có được thay bằng payment block không?

### Bài 5: Đổi thông tin ngân hàng

Ngày 16/06, yêu cầu đổi bị bác; tài khoản cũ được xác minh. Người yêu cầu đề nghị tự bỏ khóa rồi dùng NCC-88 cùng DK08 để lập một payment mới.

Nêu các sai lệch với quy tắc TM-08 và những dữ liệu cần đọc lại trước khi chuẩn bị PAY-08.

### Bài 6: Mất phản hồi P1

Tại 09:03, P1 chưa có phản hồi và P2 bị trả. Một người đề nghị gửi lại cả PAY-08 11 triệu. Tại 09:10, BK-81 xuất hiện 10 triệu.

Cách xử lý nào giữ đúng dữ kiện? Nếu gửi lại cả lô mà không kiểm tra, nguy cơ nào phát sinh?

### Bài 7: Sửa P2

P2 trả IN-08 1 triệu bị trả do mã thụ hưởng. Đến 10:00, PAY-08R chỉ P2R tham chiếu P2 được duyệt. BK-82 gửi cùng thông báo hai lần.

Có bao nhiêu lệnh thay thế cần gửi và bao nhiêu dòng tiền BK-82 cần ghi nhận? Có lập thêm IN-08 không?

### Bài 8: Kết luận cuối kỳ

NCC-08 đã được chi 10 triệu, VC-01 chi 1 triệu, VC-02 có giá trị cước bán chấp nhận 1,1 triệu chưa chi. Chỉ xét các nghĩa vụ supplier của nhánh này.

Tính AP cuối kỳ và tổng dòng tiền chi duy nhất. Vì sao không lấy số VC-02 đòi 1,15 triệu hoặc nhánh IV-81 nháp 6,1 triệu cộng vào?

## 15. Tự đối chiếu đáp án

### Bài 1

Có thể đề xuất 4 triệu của IV-82. AP vẫn Có 10 triệu sau bước chỉ tạo proposal vì chưa có thanh toán. Giới hạn kết luận: chỉ automatic proposal với các tiêu chí đã chốt; không chứng minh manual path, ngân hàng hoặc các company code khác.

### Bài 2

Supplier block còn hiệu lực nên không chi cả hai theo điều kiện ca. Gỡ item không gỡ cấp supplier. Không mở quyền mua mới M01: đó là quyết định mua riêng, chưa được phê duyệt thay đổi.

### Bài 3

Giữ chặn đơn mới; cho nhận đúng 40 chiếc của PO-08 đã duyệt; giữ khóa thanh toán đến khi xác minh đủ điều kiện. Sau invoice đợt hai hợp lệ, AP NCC-08 Có 6 + Có 4 = Có 10 triệu trước chi.

### Bài 4

Vượt 1 chiếc, tương ứng 100.000 VND. Bản nháp sai 6.100.000; invoice đúng 60 chiếc 6.000.000. Theo đề, bản nháp chưa được ghi nên không thành AP 6,1 triệu. Payment block không thay kiểm soát trùng supplier/số invoice/giá trị.

### Bài 5

Người yêu cầu không được tự xác minh/gỡ; NCC-88 cùng DK08 phải xác minh trước khi cấp mã, không dùng đi vòng. Cần đọc quyết định bác đổi, dữ liệu tài khoản cũ đã xác minh, trạng thái master/confirmation, item/source blocks và thông tin nhận tiền thực tế trong proposal/lệnh. Release thanh toán không mở mua mới.

### Bài 6

Tra cứu P1 theo mã gốc; giữ P2 với trạng thái bị từ chối để xử lý riêng. BK-81 chứng minh một lần ghi nợ 10 triệu của P1 cần được đối chiếu đúng hai invoice. Không gửi lại P1 hoặc toàn lô; nguy cơ là chi P1 thêm lần nữa hoặc lặp P2 ngoài quy trình sửa.

### Bài 7

Chỉ lệnh thay thế P2R trong PAY-08R cho nghĩa vụ 1 triệu. Hai thông báo cùng BK-82 chỉ phản ánh một dòng tiền 1 triệu theo ca. Giữ lịch sử P2/P2R và không lập lại IN-08.

### Bài 8

```text
AP cuối kỳ = NCC-08 0 + VC-01 0 + VC-02 1.100.000
           = Có 1.100.000 VND
Tiền chi duy nhất = BK-81 10.000.000 + BK-82 1.000.000
                 = 11.000.000 VND
```

1,15 triệu là số VC-02 đòi do lặp phụ phí, chỉ chấp nhận 1,1 triệu. Nháp 6,1 triệu là nhánh sai số lượng chưa ghi, không được cộng với IV-81 đúng 6 triệu. Các nhánh không làm tăng nghĩa vụ của ca chính.

## 16. Phiếu kiểm tra trước khi kết luận khóa đúng

- Tôi đã nêu đúng supplier, company code và khoản FI chưa?
- Nguyên nhân thuộc cả supplier hay chỉ một invoice?
- Payment block có đang bị nhầm với purchasing/posting block không?
- Các điều kiện chọn ngoài block đã được kiểm chứng chưa?
- Block reason có thuộc tính proposal/manual path phù hợp mục tiêu không?
- Khi gỡ một lớp, tôi đã đọc các lớp khóa và confirmation còn lại chưa?
- Quyền nhận nốt PO-08 có được giữ tách khỏi mua mới và thanh toán không?
- Người xác minh/phê duyệt có độc lập theo dữ kiện TM-08 không?
- Proposal hiện tại có đúng thông tin thụ hưởng được duyệt và đúng thời điểm không?
- ACK, payment posted, bank debit và AP clearing đã được phân biệt chưa?
- P1/P2/P2R và BK-81/BK-82 có được xử lý đúng một lần theo tham chiếu không?
- Kết luận có phân biệt kỳ vọng từ tài liệu với kết quả thực sự đã chạy không?

Một so sánh khóa có giá trị khi giải thích được khoản nào bị giữ, khoản nào còn được xét và vì sao. Giữ đúng phạm vi quyết định cùng chuỗi chứng từ giúp nhóm giải phóng nghĩa vụ hợp lệ mà vẫn bảo toàn các ngoại lệ chưa được xác minh.
