# Đối chiếu lần chạy lại sau khi gỡ chặn để bảo đảm một hóa đơn chỉ được thanh toán một lần

Gỡ payment block chỉ thay đổi điều kiện cho phép xử lý thanh toán. Nó không chứng minh một hóa đơn chưa từng được thanh toán, không xác nhận ngân hàng đã từ chối lệnh cũ và không làm cho mọi proposal có sẵn tự trở thành dữ liệu mới nhất. Trước khi chạy lại, cần đối chiếu đồng thời hóa đơn, proposal, payment document, clearing và kết quả ngân hàng.

Trong module SAP_FUNCTIONAL, bài này rèn cách kiểm chứng một thay đổi nghiệp vụ xuyên suốt dữ liệu chủ, chứng từ và bút toán. Trọng tâm là giải thích vì sao một khoản xuất hiện ở lần chạy mới và chứng minh rằng nó không tạo thêm lần chi ngoài nghĩa vụ đã được phê duyệt.

Tình huống sử dụng là **thuong-mai — TM-08**, công ty TM01, tháng 06/2026, giờ Việt Nam. Chỉ dùng môi trường thử và dữ liệu ngân hàng giả lập. Những bảng “kỳ vọng” trong bài chưa phải kết quả đã chạy trên SAP.

Sau bài học, người học cần:

- Lập được ảnh chụp trạng thái trước và sau gỡ block theo đúng phạm vi.
- Phân loại chính xác đang chạy lại proposal, payment run, tạo lại payment medium hay xử lý lại phản hồi.
- Chứng minh quan hệ giữa hóa đơn và các lần gửi thanh toán, thay vì chỉ đếm run ID.
- Xử lý đúng lệnh mất phản hồi, lệnh bị trả và thông báo gửi lại.
- Kết luận theo cả số dư công nợ, số tiền ngân hàng và dấu vết từng chứng từ.

## 1. Xác định “chỉ thanh toán một lần” trong phạm vi bài

Ca PAY-08 yêu cầu trả đầy đủ các hóa đơn được chọn, không có thuế, chiết khấu, chênh lệch tỷ giá hoặc thanh toán từng phần. Trong phạm vi này, mục tiêu là mỗi nghĩa vụ được thanh toán thành công đúng số tiền đã duyệt và không bị chi thêm khi gỡ block/chạy lại.

Không dùng cách đếm đơn giản “một invoice phải có đúng một dòng kỹ thuật ở mọi bảng”. Một lần thanh toán có thể liên quan nhiều chứng từ kế toán và thông điệp. Một invoice cũng có thể được trả từng phần hợp lệ trong quy trình khác; trường hợp đó phải đối chiếu tổng và phần còn lại theo thiết kế riêng.

| Chỉ tiêu | Ý nghĩa | Có đủ để kết luận không trả trùng? |
|---|---|---|
| Số run ID | Số lần xử lý chương trình được nhận diện | Không |
| Số file đã tạo/tải xuống | Số đầu ra hoặc bản sao đầu ra | Không |
| Số lần gửi lệnh | Số yêu cầu gửi ra kênh thanh toán | Không |
| Số payment document còn hiệu lực | Trạng thái kế toán thanh toán | Cần nhưng chưa đủ |
| Số tiền ngân hàng ghi nợ duy nhất | Biến động tiền thực tế đã nhận diện | Cần đối chiếu với đúng nghĩa vụ |
| Số dư invoice và clearing | Khoản phải trả còn lại và cách được tất toán | Cần đối chiếu với payment và ngân hàng |

Trong TM-08, P2 có một lần gửi bị từ chối và một lệnh thay thế P2R thành công. Đây không phải hai khoản chi thành công nếu lịch sử, kế toán và sao kê được xử lý đúng. Ngược lại, cùng một file được gửi hai lần có thể dẫn tới hai khoản chi dù SAP chỉ còn một invoice đã clearing.

Tiêu chí thực hành cần viết theo nghĩa vụ:

> Số tiền chi thành công được xác nhận cho một nghĩa vụ, sau các hoàn trả có liên quan nếu thực tế có, phải khớp số tiền được phép trả; các yêu cầu đang chờ phải được theo dõi riêng và không tạo thêm lệnh khi chưa rõ kết quả cũ.

TM-08 không có khoản tiền ngân hàng đã chi rồi được hoàn trả. P2 là lệnh bị từ chối. Không tự thêm một khoản hoàn tiền vào ca để làm số tổng khớp.

## 2. Dữ kiện TM-08 cần có để tự giải bài

### 2.1. Hóa đơn và khoản phải trả

| Chứng từ | Nhà cung cấp | Ngày của ca | Số tiền VND | Trạng thái nguồn cần giữ |
|---|---|---|---:|---|
| IV-81 | NCC-08 | 04/06 | 6.000.000 | Hóa đơn đúng cho 60 chiếc; ban đầu chưa thanh toán |
| IV-82 | NCC-08 | 07/06 | 4.000.000 | Hóa đơn cho 40 chiếc còn lại của PO-08 |
| IN-08 | VC-01 | 15/06 | 1.000.000 | Hóa đơn cước mua |
| Khoản cước bán đã chấp nhận | VC-02 | Theo hồ sơ vận tải | 1.100.000 | Chưa chi, không thuộc PAY-08 |

Tổng phải trả NCC-08 trước thanh toán là **10.000.000 VND**. PAY-08 gồm số này và IN-08 của VC-01, tổng **11.000.000 VND**. Thuế, chiết khấu và FX trong ca chính đều bằng 0.

Bản nháp IV-81 với 61 chiếc vượt 1 chiếc, tương ứng 100.000 VND, phải được giữ để xử lý sai lệch. Chỉ bản đúng 60 chiếc được ghi nhận. Không đưa bản nháp sai vào công nợ hoặc lần chạy lại.

### 2.2. Khóa và điều kiện gỡ khóa

Ngày 05/06, HOLD-08 đình chỉ mua mới vì đề nghị đổi tài khoản NCC-08. Quy tắc ca yêu cầu giữ nguyên 40 chiếc còn mở của PO-08 và công nợ 6.000.000 đã có. Trưởng mua duyệt nhận nốt đơn cũ ngày 07/06, không mở quyền đặt mới.

Kế toán khóa thanh toán độc lập đến khi kiểm soát viên xác minh qua đầu mối đã đăng ký vào **16/06**. Hồ sơ đổi ngân hàng bị bác; tiếp tục dùng tài khoản thử cũ **TK08** đã xác minh. Người đề nghị không được tự gỡ khóa.

Một nhánh thử riêng chỉ khóa IV-81: IV-82 vẫn có thể được đề xuất nếu không còn khóa cấp đối tác và các điều kiện khác đều đáp ứng. Nhánh này không thay đổi số thanh toán của ca PAY-08 chính.

### 2.3. Diễn biến ngân hàng mô phỏng

Ngày 18/06, NV-LAP lập PAY-08, NV-DUYET kiểm tra và duyệt trước khi gửi:

| Lệnh | Người thụ hưởng | Hóa đơn | Số tiền VND |
|---|---|---|---:|
| P1 | NCC-08 | IV-81 và IV-82 | 10.000.000 |
| P2 | VC-01 | IN-08 | 1.000.000 |
| **Tổng** | | | **11.000.000** |

| Giờ 18/06 | Sự kiện | Kết quả cần kiểm chứng |
|---|---|---|
| 09:00 | ACK-08 xác nhận nhận tệp | Cả P1 và P2 vẫn chờ kết quả |
| 09:03 | P1 mất phản hồi, P2 bị trả do sai mã thụ hưởng | Tra cứu P1 theo mã gốc; không gửi lại cả lô; IN-08 còn mở sau xử lý phù hợp |
| 09:10 | BK-81 ghi nợ 10.000.000 cho P1 | Khớp IV-81/IV-82; chỉ một lần ghi nợ |
| 10:00 | Sửa mã VC-01, duyệt PAY-08R | Chỉ có P2R 1.000.000, tham chiếu P2 |
| 10:15 | BK-82 ghi nợ 1.000.000 cho P2R; thông báo được gửi lại | Chỉ hai dòng sao kê duy nhất, tổng chi 11.000.000 |

Các nhánh thuế giả lập, giao dịch nội bộ IC-08 và bảng vốn lưu động là ca độc lập, không cộng vào phép đối chiếu này.

## 3. Phân loại việc “chạy lại” trước khi thao tác

Một lỗi thường gặp là dùng cùng cụm “chạy lại thanh toán” cho nhiều thao tác khác nhau.

| Thao tác | Đối tượng đang được xử lý lại | Điều cần chứng minh trước |
|---|---|---|
| Chạy lại proposal | Lựa chọn, nhóm và xác định khoản dự kiến trả | Trạng thái invoice/block đã đúng; proposal cũ được xử lý phù hợp |
| Thực hiện payment run sau gỡ block | Ghi nhận/xử lý các khoản được duyệt | Chưa có payment thành công hoặc đang chờ không rõ kết quả cho cùng nghĩa vụ |
| Tiếp tục/phục hồi run lỗi | Phần chương trình chưa hoàn thành | Đã biết phần nào ghi sổ, tạo đầu ra hoặc gửi đi |
| Tạo lại payment medium | Đầu ra của payment đã tồn tại | Không vô tình tạo thêm payment hoặc gửi trùng file |
| Gửi lại lệnh ra kênh ngân hàng | Yêu cầu thanh toán bên ngoài | Kết quả lệnh cũ đã được xác định; cách dùng tham chiếu được kiểm soát |
| Nhận lại phản hồi/sao kê | Thông tin kết quả đã hoặc chưa được xử lý | Nhận diện được thông điệp trùng và không ghi sổ lại |

SAP có chức năng riêng để tạo lại payment media khi bước tạo đầu ra bị lỗi sau khi payment đã được tạo. Do đó lỗi file không đồng nghĩa cần tạo payment run mới cho cùng invoice. [SAP Help – Recreating Payment Media](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/705b7d3451be4f6b895f77d44614e3d1.html)

Ngay khi tiếp nhận yêu cầu hỗ trợ, ghi một câu có đối tượng cụ thể, ví dụ: “IV-81 đã được gỡ block nhưng chưa được đề xuất”, “payment đã posted nhưng chưa có file” hoặc “P1 đã gửi nhưng chưa có kết quả”. Ba mô tả này dẫn tới ba hướng xử lý khác nhau.

## 4. Lập dấu vết nhận diện xuyên suốt

### 4.1. Khóa nhận diện hóa đơn và nghĩa vụ

Trong hồ sơ đối chiếu SAP, lưu company code, fiscal year, accounting document và dòng nhà cung cấp; đồng thời giữ số invoice nguồn và supplier reference. Chỉ một chuỗi số chứng từ không có mã công ty/năm có thể không đủ để xác định đúng đối tượng.

Đối với MM, giữ thêm logistics invoice và liên kết kế toán. PO hoặc số hóa đơn nhà cung cấp giúp nối nghiệp vụ, nhưng không tự thay thế nhận diện chứng từ SAP cụ thể.

Có hai rủi ro khác nhau:

- Cùng một open item bị đưa tới nhiều lần chi ngoài ý muốn.
- Cùng một nghĩa vụ nguồn đã bị tạo thành hai invoice SAP khác nhau rồi mỗi invoice đều được trả một lần.

Bài tập chính tập trung vào rủi ro thứ nhất. Khi thấy nguồn hóa đơn giống nhau ở hai chứng từ khác nhau, phải mở rộng đối chiếu ghi nhận trùng; không kết luận an toàn chỉ vì mỗi số chứng từ chỉ xuất hiện một lần.

### 4.2. Bảng nối chứng từ

| Lớp nhận diện | Giá trị nghiệp vụ trong TM-08 | Giá trị thực tế phải thu khi chạy |
|---|---|---|
| Nghĩa vụ NCC-08 | IV-81; IV-82 | Supplier, company code, năm, document/item, số tiền còn mở |
| Lần chạy SAP | Lần được gắn với PAY-08 | Run date, run ID và trạng thái |
| Proposal/payment | P1 cho hai invoice | Số payment/clearing và danh sách item |
| Đầu ra | File/lô PAY-08 | Payment medium/group và trạng thái đầu ra |
| Lệnh ngân hàng thử | P1, P2, P2R | Mã lệnh, tham chiếu gốc và trạng thái từng lần |
| Phản hồi | ACK-08, kết quả từ chối P2 | ID thông báo, thời gian, mã trạng thái và đối tượng |
| Sao kê | BK-81; BK-82 | ID dòng, tham chiếu, số tiền và chứng từ hạch toán |

Run date và identification giúp nhận diện lần chạy SAP. Chúng không thay thế mã nghĩa vụ hoặc mã lệnh ngân hàng. Đổi run ID để tạo một lần xử lý mới không làm cho invoice cũ trở thành nghĩa vụ mới.

Các mã PAY-08 và IV-81 là mã của bài. Khi thực hành, ánh xạ chúng sang số thật trong sandbox; không bắt buộc một chuỗi nghiệp vụ phải được nhập vào mọi trường kỹ thuật.

## 5. Chụp trạng thái trước gỡ block

Để chứng minh tác động của việc gỡ chặn, cần có trạng thái trước đó. Một ảnh màn hình sau gỡ block không cho biết invoice đã bị giữ bởi lý do nào, trong thời gian nào và đã có payment trước đó hay chưa.

### 5.1. Dữ liệu tối thiểu cần giữ

| Nhóm | Thông tin trước thay đổi |
|---|---|
| Invoice | Số tiền gốc, số tiền còn mở, supplier, company code, currency |
| Block | Cấp tài khoản hay item, lý do, người đặt, phạm vi hiệu lực |
| Nguồn sai lệch | Hồ sơ xác minh hoặc sai lệch Invoice Verification liên quan |
| Proposal | Có/không có; run date/ID; invoice nằm ở payment hay exception |
| Kế toán | Payment document, clearing status/date/document nếu đã có |
| Ngân hàng | Chưa gửi, đã gửi, đang chờ, từ chối hay đã ghi nợ |
| Đầu ra | File/payment medium nào đã tồn tại, đã tải hoặc đã chuyển đi |
| Phê duyệt | Ai được phép gỡ block và phê duyệt thanh toán |

Trạng thái “không biết” phải được ghi rõ và giải quyết trước khi tạo thêm lệnh chi. Không đổi nó thành “chưa trả” chỉ vì chưa tìm thấy ảnh xác nhận thành công.

### 5.2. Phân biệt nhiều nguyên nhân chặn

Manage Payment Blocks hỗ trợ block tài khoản nhà cung cấp hoặc open invoice; các phạm vi này phải được đọc riêng. [SAP Help – Manage Payment Blocks](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/fb5d2d65546b434e967c5f1193854380.html?locale=en-US&q=manage+supplier+line+items)

Một invoice đã hết block ở dòng công nợ vẫn có thể chưa thanh toán được vì block tài khoản, trạng thái xác nhận dữ liệu chủ, điều kiện đến hạn, dữ liệu phương thức/ngân hàng hoặc proposal khác đang giữ. Vì vậy không lặp thao tác gỡ block để thử cho đến khi hết lỗi.

Trong Public Edition, SAP có tình huống payment proposal báo “Unconfirmed change to master record” do thay đổi dữ liệu chủ nhạy cảm chưa được xác nhận. Cần phân biệt trạng thái này với payment block người dùng vừa gỡ. [SAP KBA 3419853 – Unconfirmed change to master data](https://userapps.support.sap.com/sap/support/knowledge/en/3419853)

Với NCC-08, phê duyệt nhận nốt PO-08 ngày 07/06 không thay cho xác minh thanh toán ngày 16/06. Bằng chứng phải nối được lý do gỡ block với việc bác hồ sơ đổi tài khoản và tiếp tục dùng TK08 cũ, thay vì chỉ ghi “đã mở lại supplier”.

## 6. Gỡ block và lập tập khoản được phép chọn lại

### 6.1. Kiểm tra điều kiện gỡ block

Trước khi thay đổi, xác nhận:

1. Lý do chặn đã được xử lý bằng hồ sơ có căn cứ.
2. Người thao tác có quyền đúng phạm vi, không phải người đề nghị tự gỡ.
3. Không có block nguồn hoặc block tài khoản khác còn cần duy trì.
4. Dữ liệu thụ hưởng cuối cùng khớp phiên bản đã được xác minh.
5. Invoice/payment không có tình trạng bên ngoài chưa rõ kết quả.
6. Có bằng chứng trước/sau và lý do thay đổi.

Đối với TM-08, việc xác minh ngày 16/06 giải quyết đề nghị đổi tài khoản, không làm thay đổi tổng phải trả NCC-08 10.000.000 VND. Nếu công nợ tự giảm chỉ vì gỡ block, cần kiểm tra có thao tác khác như clearing/reversal đã được thực hiện cùng lúc hay không.

### 6.2. Phân nhóm invoice trước khi tạo proposal mới

| Trạng thái đã xác minh | Có thể đưa vào tập xem xét lần mới? | Cách xử lý |
|---|---|---|
| Open, chưa có lệnh gửi, block đã được gỡ hợp lệ | Có, nếu đủ điều kiện còn lại | Kiểm tra phương thức, ngày và selection |
| Open nhưng còn block khác | Chưa | Xử lý đúng nguyên nhân còn lại |
| Đã clearing và có bằng chứng chi thành công | Không trả lại cùng nghĩa vụ | Đối chiếu trạng thái và loại khỏi lần mới |
| SAP đã xử lý nhưng kết quả ngân hàng chưa rõ | Không tạo thêm lệnh chỉ để thử | Truy vấn theo mã gốc |
| Lệnh cũ bị từ chối, invoice đã được phục hồi phù hợp | Có thể xem xét lệnh thay thế được duyệt | Giữ lịch sử, dùng tham chiếu tới lần cũ |
| Invoice nằm trong proposal khác | Chưa tạo xử lý chồng chéo | Xác định proposal giữ và xử lý theo trạng thái |
| Payment đã tạo, chỉ bước tạo medium bị lỗi | Không coi là invoice cần trả mới | Phục hồi bước đầu ra đúng đối tượng |

Đây là cách phân loại nghiệp vụ cho phép thử, không phải công thức SQL thay thế logic payment program. Phải dùng trạng thái và chức năng được SAP hỗ trợ.

SAP mô tả việc supplier/customer đang nằm trong proposal khác có thể ngăn selection, nhằm tránh xử lý đồng thời trong nhiều proposal. Các nguyên nhân khác còn gồm ngày tạo, selection và trạng thái khoản đã cleared. [SAP KBA 2859675 – Manage Automatic Payments does not select documents](https://userapps.support.sap.com/sap/support/knowledge/en/2859675)

### 6.3. Không suy ra ngày đủ điều kiện chỉ từ ngày hóa đơn

TM-08 không cung cấp payment terms, baseline hoặc ngày tạo nội bộ của các invoice SAP. Lịch PAY-08 ngày 18/06 là yêu cầu nghiệp vụ; trước khi chạy thật, cần đọc dữ liệu thử và tham số chương trình để xác nhận các khoản đủ điều kiện.

Đặc biệt, Docs. Entered Up To xét ngày tạo/nhập chứng từ, không phải posting date của invoice. Khi nhập lại bộ dữ liệu lịch sử vào sandbox ở ngày khác, cần ghi ngày tạo thực tế và không giả định ngày nghiệp vụ đã bao quát điều kiện selection. [SAP Learning – Processing Automatic Payments](https://learning.sap.com/courses/explaining-the-outgoing-payment-process/processing-automatic-payments_d64e8937-9da9-4cd2-9e8c-093e2bb407f8)

Nếu khoản chưa xuất hiện sau gỡ block, phải đọc log. Không đổi baseline, payment terms hoặc ngày chương trình chỉ để buộc tổng bằng 11.000.000. Những thay đổi này có thể làm phép thử mất ý nghĩa vì đồng thời thay nhiều điều kiện.

## 7. Đối chiếu proposal trước và sau thay đổi

### 7.1. Tạo một phiên bản có thể so sánh

Ghi lại cặp run date/identification, thời điểm proposal được tạo, tham số, số invoice, số payment, tổng tiền và exception. Sau thay đổi, giữ cùng các thông tin đó để giải thích phần khác nhau.

Manage Automatic Payments cung cấp các danh sách, trạng thái và log để kiểm tra proposal/payment. Không dùng việc chỉ refresh màn hình như bằng chứng rằng selection đã được tính lại. [SAP Help – Manage Automatic Payments](https://help.sap.com/docs/r/031c345485b84c8c94265be9ef61d3a8/2602.500/en-US/45698054f87c033de10000000a441470.html)

Ở luồng F110 của SAP S/4HANA/Private Edition, KBA 2205988 mô tả thay đổi chứng từ bên ngoài sau khi tạo proposal, như thêm payment block, có thể không được phản ánh trong proposal đã có. Vì vậy cần kiểm tra thực tế dữ liệu proposal sau thay đổi; không suy diễn một cơ chế tự cập nhật chung cho mọi edition. [SAP KBA 2205988 – Documents changed externally are not reflected in proposal](https://userapps.support.sap.com/sap/support/knowledge/en/2205988)

Tùy trạng thái và chức năng được cấp, có thể cần sửa proposal theo cách được hỗ trợ hoặc xử lý proposal cũ rồi tạo lại. Chỉ làm sau khi xác nhận chưa có payment/đầu ra bên ngoài cần bảo toàn; không áp dụng “xóa rồi chạy lại” cho mọi trường hợp.

### 7.2. Lập bảng chênh lệch thay vì chỉ so tổng

| Invoice | Có trong proposal trước? | Có trong proposal sau? | Lý do thay đổi phải ghi |
|---|---|---|---|
| IV-81 | Ghi từ quan sát | Ghi từ quan sát | Block nào được gỡ, quyền và thời điểm |
| IV-82 | Ghi từ quan sát | Ghi từ quan sát | Còn open hay đã trả, có block tài khoản không |
| IN-08 | Ghi từ quan sát | Ghi từ quan sát | Có thuộc phạm vi run, trạng thái P2/P2R ra sao |
| Khoản khác | Ghi từ quan sát | Ghi từ quan sát | Vì sao được thêm/loại, có được duyệt không |

Mỗi khoản mới xuất hiện phải thuộc nhóm được phép trả ở lần này. Mỗi khoản đã trả phải có lý do được loại. Khoản vẫn bị giữ phải giữ được exception hoặc bằng chứng giải thích tương ứng.

Ví dụ, trong ca chính trước 16/06, hai invoice NCC-08 bị giữ vì khóa thanh toán. Sau xác minh và gỡ block hợp lệ, nếu chưa có payment cho chúng và điều kiện còn lại đều đáp ứng, proposal mới có thể chọn tổng 10.000.000 VND. Nếu phạm vi gồm thêm IN-08, tổng danh sách nghiệp vụ được duyệt là 11.000.000 VND.

Không lấy tổng 11.000.000 của PAY-08 làm kỳ vọng cho mọi nhánh. Nhánh chỉ kiểm tra NCC-08 hoặc nhánh đã trả IV-82 có tổng hợp lệ khác.

### 7.3. Kiểm tra dữ liệu bên trong nhóm thanh toán

Hai invoice được chọn đúng nhưng nhóm thanh toán có thể chưa phù hợp nếu sai người thụ hưởng, ngân hàng hoặc phương thức. Đọc chi tiết payment, không chỉ tên supplier ở danh sách ngoài.

Revise Payment Proposals hỗ trợ xem exception và sửa một số dữ liệu thanh toán, block/unblock hoặc phân lại khoản theo chức năng và quyền thực tế. Sau sửa phải rà soát lại tác động số tiền và dữ liệu thụ hưởng. [SAP Help – Revise Payment Proposals](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/de567c542889063de10000000a441470.html)

Để đáp ứng P1 của TM-08, hai invoice NCC-08 phải được nối với lệnh 10.000.000 như thiết kế ca. Nếu cấu hình/dữ liệu làm tách payment, ghi nhận và giải thích; không tự khẳng định mọi invoice cùng supplier luôn được gộp. Số payment document hoặc số file không phải thước đo độc lập của việc trả trùng.

### 7.4. Phê duyệt phải gắn với phiên bản sau gỡ block

NV-DUYET cần kiểm tra nội dung thực sự sẽ được xử lý: invoice, số tiền, thụ hưởng, tham chiếu và phần được thêm sau gỡ block. Không dùng dấu duyệt của một proposal cũ để chứng minh khoản mới được chọn đã được xem.

Nếu có thay đổi quan trọng sau duyệt, thực hiện lại kiểm soát theo thiết kế. Phép thử phải ghi người thay đổi, người kiểm tra và phiên bản kết quả được phép đi tiếp.

## 8. Nhánh thử độc lập: IV-82 đã trả, sau đó gỡ block IV-81

Đây là **phần mở rộng kiểm thử của nhánh chỉ khóa IV-81**, không phải diễn biến thanh toán chính PAY-08. Đặt lại dữ liệu trước khi thử. Không cộng các khoản dưới đây vào P1/BK-81 của ca chính.

Điều kiện ban đầu:

- IV-81 có số phải trả 6.000.000, đang bị payment block.
- IV-82 có số phải trả 4.000.000, không bị block.
- Không còn block cấp đối tác.
- Các điều kiện ngày, phương thức và ngân hàng đã được xác nhận phù hợp.
- Chưa có payment thành công hoặc lệnh đang chờ cho hai invoice.

### 8.1. Kỳ vọng qua các lần kiểm tra

| Bước của nhánh | Trạng thái IV-81 | Trạng thái IV-82 | Tập cần trả mới |
|---|---|---|---|
| A — tạo proposal đầu | Open, blocked, 6.000.000 | Open, đủ điều kiện, 4.000.000 | Chỉ IV-82: 4.000.000 |
| B — nếu được phép thực hiện thanh toán thử IV-82 và đã xác nhận thành công | Open, blocked, 6.000.000 | Đã trả/cleared đúng, 0 còn phải trả | Chưa mở IV-81 |
| C — gỡ block IV-81 có phê duyệt, tạo proposal mới | Open, đủ điều kiện, 6.000.000 | Đã trả, 0 còn phải trả | Chỉ IV-81: 6.000.000 |
| D — sau khi IV-81 cũng được trả thành công | Đã trả, 0 | Đã trả, 0 | Không có khoản trả mới của hai invoice |

Điều kiện “đã xác nhận thành công” ở bước B gồm cả đối chiếu kế toán và kết quả kênh thử theo mô hình dùng. Nếu IV-82 chỉ được đề xuất mà chưa thực hiện, không được dùng kỳ vọng ở bước C như thể nó đã trả.

### 8.2. Vì sao lần mới phải là 6.000.000?

Tại bước C, tổng invoice gốc vẫn là 10.000.000 nhưng 4.000.000 đã được thanh toán hợp lệ. Gỡ block IV-81 chỉ mở phần 6.000.000 còn phải trả; nó không tạo lại nghĩa vụ 4.000.000 của IV-82.

Các kết quả cần phân tích:

- Proposal mới chỉ IV-81 6.000.000: phù hợp nếu toàn bộ điều kiện của nhánh đúng.
- Proposal mới lại gồm IV-82: kiểm tra clearing, reset/reverse đã xảy ra hay invoice bản sao.
- Proposal mới không có IV-81: kiểm tra block còn lại, dữ liệu phương thức, ngày và proposal khác.
- Proposal mới 10.000.000: không đạt kỳ vọng của nhánh đã trả IV-82; phải giải thích từng dòng trước khi đi tiếp.

Tổng chi thành công cuối nhánh là 4.000.000 + 6.000.000 = 10.000.000, nhưng bằng tổng vẫn chưa đủ. Cần chứng minh IV-82 chỉ được chi 4.000.000 và IV-81 chỉ được chi 6.000.000, không có một khoản thừa bị bù bằng khoản thiếu khác.

### 8.3. Kiểm tra lại sau khi cả hai đã hoàn tất

Tạo một proposal kiểm tra trong phạm vi được phép và đúng dữ liệu nhánh. Kỳ vọng không có thêm số tiền cần trả cho IV-81/IV-82 đã hoàn tất. Không cần gửi thêm lệnh ngân hàng để chứng minh điều này.

Nếu thao tác reset clearing làm các dòng mở lại, trạng thái open mới không chứng minh tiền chưa đi. Phải nối với lý do reset và kết quả ngân hàng trước khi cho phép chọn trả lần nữa.

## 9. Đối chiếu kế toán và kết quả ngân hàng khi chạy lại

### 9.1. Hai trục trạng thái

| Trạng thái SAP | Trạng thái ngân hàng | Kết luận cho lần chạy lại |
|---|---|---|
| Invoice open, chưa có payment | Chưa gửi lệnh | Có thể xem xét nếu đủ điều kiện |
| Payment đã ghi sổ/clearing | Chờ phản hồi | Không tạo lệnh mới chỉ vì chưa có xác nhận cuối |
| Payment đã ghi sổ/clearing | Đã ghi nợ thành công | Không trả lại cùng nghĩa vụ |
| Payment đã ghi sổ/clearing | Từ chối chắc chắn | Xử lý phục hồi phù hợp rồi mới xem xét trả lại |
| Invoice open sau reset | Lệnh cũ chưa rõ kết quả | Chưa được coi là khoản an toàn để trả mới |
| Invoice open sau phục hồi hợp lệ | Lệnh cũ bị từ chối, không có khoản chi thành công | Có thể lập lệnh thay thế được duyệt |

Trong luồng thanh toán invoice thông thường, payment run có thể ghi sổ và clearing trước khi việc thực hiện tại ngân hàng được đối chiếu. Vì vậy cần cả hai trục, không dùng clearing status làm kết luận duy nhất về tiền bên ngoài. [SAP Learning – Managing Payments](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/managing-payments_a9f1072a-4f45-46db-a927-cf7f7048b97b)

Thiết kế khác có thể dùng payment order hoặc cách ghi sổ khác. Người học phải công bố mô hình của sandbox trước khi lập kỳ vọng; không lấy thời điểm clearing của mô hình này áp cho mô hình kia.

### 9.2. Reset clearing không đồng nghĩa hủy dòng tiền

Nếu reset clearing, các khoản kế toán có thể mở lại; nếu reset và reverse, có thêm bút toán đảo. Phải phân biệt thao tác này với việc ngân hàng thu hồi hoặc hoàn tiền. [SAP Help – Clearing Process](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/a21af993466648b994144cdd15ab1a39.html)

Ví dụ kiểm soát: người dùng reset một payment đã thực sự chi thành công, sau đó invoice lại xuất hiện ở proposal. Chỉ kiểm tra open item sẽ dẫn tới nguy cơ trả lần hai. Bằng chứng cần có lệnh gốc và sao kê để ngăn quyết định sai.

Trong ca P2 bị từ chối, nếu SAP đã posted/cleared IN-08, cần phục hồi theo quy trình thích hợp để đạt yêu cầu IN-08 còn mở. Accounts Payable của SAP có bước reset/reverse payment cho trường hợp ngân hàng không thực hiện khoản đã ghi sổ. [SAP Help – Accounts Payable: Reset and Reverse Cleared Items](https://help.sap.com/docs/s4hana-cloud-best-practices/accounts-payable-j60-cl/reset-and-reverse-cleared-items)

Không tự động áp dụng bước đảo cho P1 đang mất phản hồi. P1 chưa có bằng chứng bị từ chối; BK-81 sau đó chứng minh đã ghi nợ 10.000.000. Đảo nội bộ và gửi lại lúc chưa rõ kết quả sẽ làm tăng rủi ro thay vì giải quyết nó.

## 10. PAY-08: chạy lại có chọn lọc theo từng lệnh

### 10.1. ACK không đóng hồ sơ thanh toán

09:00, ACK-08 chỉ xác nhận nhận tệp. Cả P1 và P2 vẫn chờ kết quả. Nếu một màn hình tổng hợp đánh dấu file “đã nhận”, người kiểm tra vẫn phải mở trạng thái từng lệnh.

Tại thời điểm này, không tạo PAY-08 lần hai chỉ vì chưa thấy hai dòng sao kê. Khoảng chờ kết quả phải được quản lý bằng tra cứu và theo dõi mã gốc, không bằng tăng số lần gửi.

### 10.2. P1 mất phản hồi phải giữ nguyên dấu vết

09:03, P1 chưa có kết quả cuối. Hồ sơ tra cứu tối thiểu gồm:

- Lô PAY-08, lệnh P1 và tham chiếu gốc.
- NCC-08, số tiền 10.000.000 VND.
- Hai invoice IV-81 và IV-82.
- Thời điểm/kết quả gửi đã biết.
- Payment/clearing trong SAP và các phản hồi đã nhận.

Không đổi mã để tạo P1 mới, không gộp P1 vào lô chạy lại cho P2. 09:10, BK-81 ghi nợ đúng 10.000.000 cho P1; dùng bằng chứng này để kết luận kết quả, đối chiếu hai invoice và đóng tình trạng chưa rõ.

Nếu chỉ nhìn “mất phản hồi” rồi ghi hai lệnh P1 khác nhau, một cơ chế kiểm tra trùng dựa trên mã lệnh cũ có thể không nhận ra chúng là cùng nghĩa vụ. Yêu cầu của bài là bảo toàn quan hệ nghiệp vụ, không chỉ bảo toàn một chuỗi ký tự trong hệ thống.

### 10.3. P2 bị trả chỉ được thay thế sau xử lý đúng

P2 bị trả vì sai mã thụ hưởng VC-01, khác tình trạng của P1. Cần có lý do từ chối và xác nhận trạng thái IN-08 sau phục hồi theo mô hình kế toán đã chọn.

Trước khi tạo P2R, đối chiếu:

1. P2 cũ đã được nhận diện là bị từ chối.
2. Không có bằng chứng chi thành công của P2 cần xử lý.
3. IN-08 là hóa đơn hiện hữu đúng 1.000.000, còn nghĩa vụ phải trả.
4. Nếu payment cũ đã ghi sổ, chứng từ phục hồi có liên kết và được kiểm tra.
5. Mã thụ hưởng được sửa đúng, không thay invoice hoặc tạo supplier mới để đi vòng.
6. NV-DUYET duyệt lại lô mới theo đúng phạm vi.

10:00, PAY-08R chỉ có **P2R 1.000.000 VND**, tham chiếu **P2**. Không lập thêm hóa đơn IN-08. Một yêu cầu gửi thay thế không tạo nghĩa vụ kế toán mới.

### 10.4. Sổ theo dõi các lần gửi

| Nghĩa vụ | Lần gửi | Số tiền yêu cầu | Kết quả cuối trong ca | Số tiền chi thành công duy nhất |
|---|---|---:|---|---:|
| IV-81 + IV-82 | P1/PAY-08 | 10.000.000 | BK-81 ghi nợ | 10.000.000 |
| IN-08 | P2/PAY-08 | 1.000.000 | Bị từ chối | 0 |
| IN-08 | P2R/PAY-08R | 1.000.000 | BK-82 ghi nợ | 1.000.000 |
| **Tổng** | | **12.000.000** | | **11.000.000** |

12.000.000 là tổng số tiền trên các yêu cầu gửi có lịch sử trong ca, không phải tổng tiền đã chi. Số thành công duy nhất 11.000.000 mới được đối chiếu với sao kê và nghĩa vụ đã duyệt.

Bảng này cũng cho thấy vì sao một báo cáo đếm lần gửi có thể báo “IN-08 xuất hiện hai lần” nhưng chưa chứng minh đã trả trùng. Phải đọc trạng thái của P2 và P2R. Ngược lại, xóa P2 khỏi lịch sử sẽ làm mất căn cứ giải thích vì sao có lần gửi thay thế.

### 10.5. Nhận lại BK-82 không được ghi nhận thêm

10:15, BK-82 xác nhận ghi nợ 1.000.000 cho P2R rồi cùng thông báo được gửi lại. Phép thử phải chứng minh:

- Lần đầu tạo/khớp đúng một kết quả ghi nợ 1.000.000.
- Lần nhận lại được nhận diện là thông báo đã xử lý, hoặc được xử lý theo thiết kế tương đương mà không tạo tác động tài chính mới.
- Không phát sinh payment, clearing hoặc dòng sao kê thứ hai vì cùng thông báo.
- P2R vẫn liên kết tới P2 và IN-08.

Không giả định mọi giao diện SAP tự có cùng cơ chế chống trùng. Khóa nhận diện thông báo, phạm vi duy nhất và cách xử lý giao dịch phải được xác nhận trong thiết kế tích hợp thực tế.

Một file hash chỉ giúp nhận diện nội dung file trong phạm vi sử dụng. Nó không đủ để nhận diện cùng nghĩa vụ nếu file được tạo lại với thứ tự dòng, thời gian hoặc tên khác. Đối chiếu vẫn cần mã lệnh, tham chiếu gốc và liên kết invoice.

## 11. Tạo lại đầu ra và phục hồi run lỗi đúng đối tượng

### 11.1. Payment đã tồn tại nhưng chưa có medium

Nếu log chứng minh payment đã tạo thành công nhưng bước tạo payment media bị lỗi, kiểm tra chức năng tạo lại đầu ra của phiên bản đang dùng. Không chọn invoice để lập một payment mới chỉ vì chưa tải được file.

SAP mô tả các trạng thái như có payment nhưng không có file, và chức năng tạo lại media từ payment group/run. Với luồng liên quan BCM, việc tạo lại/xóa trong ứng dụng này có giới hạn riêng. SAP cũng lưu ý xóa nhóm và tạo lại media đã gửi có thể dẫn tới gửi lại ngoài ý muốn. [SAP Help – Recreating Payment Media](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/705b7d3451be4f6b895f77d44614e3d1.html)

Do đó hồ sơ phục hồi cần ghi trạng thái phát sinh lỗi, payment tồn tại, đầu ra có/không có và bằng chứng đã/chưa gửi. Việc có nút Create hoặc Delete không thay cho xác minh trạng thái bên ngoài.

### 11.2. Tải lại một file không phải tạo nghĩa vụ mới

Manage Payment Media hỗ trợ xem trạng thái, tải xuống và quản lý các media đã tồn tại. Tải lại cần được phân biệt với tạo payment và với gửi lại cho ngân hàng. [SAP Help – Manage Payment Media](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/039683576ea1a96be10000000a4450e5.html)

Trong thử nghiệm, có thể chứng minh một file được tải lại mà không tạo thêm payment document. Nhưng nếu file đó được chuyển đi thêm lần nữa, cần kiểm soát gửi và phản hồi riêng. Số file trên máy người dùng không phải số lần ngân hàng thực hiện.

### 11.3. Run failed không đồng nghĩa chưa ghi sổ

Manage Automatic Payments có quy trình phục hồi cho một số trạng thái run/proposal bị dừng, bằng các thao tác giải phóng đầu ra/proposal theo trạng thái. Cần kiểm tra phần xử lý đã hoàn tất trước khi áp dụng. [SAP Help – Resetting Unsuccessful Payments or Proposals](https://help.sap.com/docs/sap_s4hana_cloud/031c345485b84c8c94265be9ef61d3a8/26996f2bdf2f4dc0bbc318db34eeb203.html?q=payment+media)

Câu hỏi chẩn đoán nên theo thứ tự:

1. Job nào thất bại: proposal, posting, tạo medium hay truyền file?
2. Có payment/clearing document nào đã tồn tại?
3. Có file hoặc payment order nào đã được tạo?
4. Kênh bên ngoài đã nhận lệnh nào?
5. Chức năng phục hồi hiện tại sẽ tác động đúng phần nào?
6. Sau phục hồi, tập invoice cần trả mới có thay đổi đúng không?

Không dùng việc xóa output nội bộ làm bằng chứng ngân hàng chưa nhận lệnh. Với P1 mất phản hồi, việc này không thay được tra cứu P1 và BK-81.

## 12. Kiểm chứng cả xử lý đồng thời và kênh thanh toán khác

### 12.1. Hai người tạo hai proposal

Trong sandbox, có thể thử hai người cùng chọn phạm vi NCC-08 để kiểm tra khóa/proposal đang giữ tài khoản. Ghi thời điểm và run ID của từng người, kết quả log và proposal nào thực sự chứa khoản mục.

Kỳ vọng là không có hai quy trình được phép tự do thực hiện cùng nghĩa vụ mà không bị phát hiện. Nếu hệ thống từ chối vì tài khoản nằm trong proposal khác, giữ thông báo làm bằng chứng; không xóa proposal của người kia chỉ để lần của mình chạy được.

Cơ chế giữ proposal không thay thế đối chiếu ngân hàng. Sau khi proposal bị xóa, reset hoặc dữ liệu đổi, người kiểm tra vẫn phải xác định khoản nào đã gửi trước đó. Không mở một proposal mới với suy nghĩ “khóa cũ đã hết thì chắc chưa trả”.

### 12.2. Một người chạy tự động, người khác trả thủ công

Hóa đơn không được trả trùng qua hai kênh. Khi kiểm tra trước lần chạy mới, cần xem cả payment thủ công và payment tự động có liên quan.

Payment block chỉ chặn manual payment nếu thuộc tính cấu hình tương ứng được thiết lập. SAP mô tả trường hợp invoice bị block nhưng vẫn clearing thủ công được khi Manual Payments Block chưa bật. [SAP KBA 3248080 – Blocked item can still be cleared manually](https://userapps.support.sap.com/sap/support/knowledge/en/3248080)

Vì vậy phép thử cần có quyền và kênh thực tế trong phạm vi chính sách. Không kết luận không trả trùng chỉ từ việc một invoice bị loại khỏi chương trình tự động.

### 12.3. Phản hồi đến muộn sau khi đã chuẩn bị chạy lại

Đây là tình huống thử độc lập về thứ tự sự kiện, không đổi mốc PAY-08:

- Hệ thống đang chuẩn bị trả lại một khoản vì chưa có kết quả cuối.
- Trước khi thực hiện, một phản hồi thành công của lệnh cũ tới.
- Quy trình phải đọc lại trạng thái và ngăn tạo tác động chi trùng.

Bằng chứng cần có thứ tự thời gian, mã lệnh gốc, kết quả mới nhận và quyết định dừng/cập nhật lần chạy lại. Một bảng tính được chụp trước phản hồi không đủ làm căn cứ đi tiếp.

## 13. Bảng đối chiếu kết thúc và tiêu chí đạt

### 13.1. Số kiểm soát của ca chính

| Khoản | Số phải trả ban đầu của phạm vi | Chi thành công duy nhất | Số còn phải trả |
|---|---:|---:|---:|
| IV-81/NCC-08 | 6.000.000 | 6.000.000 trong P1 | 0 |
| IV-82/NCC-08 | 4.000.000 | 4.000.000 trong P1 | 0 |
| IN-08/VC-01 | 1.000.000 | 1.000.000 trong P2R | 0 |
| VC-02 | 1.100.000 | 0 | 1.100.000 |

Dòng tiền ngân hàng của PAY-08/PAY-08R chỉ gồm BK-81 10.000.000 và BK-82 1.000.000, tổng **11.000.000 VND**. Nhận lại BK-82 không làm thay đổi tổng.

Toàn ca còn có RC-08 thu khách 8.000.000. Với tiền đầu kỳ 20.000.000, tiền cuối kỳ là **17.000.000 VND**, dòng tiền thuần **âm 3.000.000 VND**. Không cộng chi phí VC-02 chưa chi hoặc P2 bị từ chối vào tiền ra.

### 13.2. Những bằng chứng bắt buộc khớp

Một kết luận đạt cần có đồng thời:

- Lý do gỡ block được xử lý và người có quyền thực hiện.
- Tập khoản được chọn sau gỡ block được giải thích theo từng invoice.
- Khoản đã trả không xuất hiện thành nghĩa vụ trả mới ngoài thiết kế.
- Payment/clearing và các reversal cần thiết có liên kết đầy đủ.
- P1 được tra theo mã gốc; không có lần chi thứ hai.
- P2R chỉ thay thế P2 bị từ chối và không có invoice mới.
- BK-81/BK-82 là hai dòng ghi nợ duy nhất; thông báo lặp không ghi sổ thêm.
- Khoản còn mở, tài khoản trung gian và tổng tiền đều được giải thích.

Khi xem khoản mở tại ngày chốt, phải ghi key date và clearing date. Một invoice đã clearing sau ngày chốt vẫn có thể xuất hiện là open tại ngày quá khứ; không coi đó là căn cứ trả lại. [SAP KBA 3169351 – Cleared Items Are Displayed As Open](https://userapps.support.sap.com/sap/support/knowledge/en/3169351)

## 14. Kịch bản kiểm thử có kỳ vọng và kết quả riêng

Các phép thử dưới đây là thiết kế; cột thực tế phải được điền bằng quan sát sau khi chạy.

| Mã | Phạm vi thử | Kỳ vọng | Thực tế |
|---|---|---|---|
| R-01 | Trước gỡ block NCC-08 trong ca chính | Giữ thanh toán theo yêu cầu đến xác minh 16/06 | Chưa thực hiện |
| R-02 | Sau gỡ block hợp lệ, chưa có payment cũ | Chỉ khoản open/đủ điều kiện được chọn; so chi tiết với ca | Chưa thực hiện |
| R-03 | Proposal tạo trước thay đổi | Phát hiện nội dung cũ nếu có; xử lý theo chức năng được hỗ trợ | Chưa thực hiện |
| R-04 | Nhánh chỉ IV-81 block, IV-82 chưa trả | Đề xuất được IV-82 4.000.000 nếu đủ điều kiện | Chưa thực hiện |
| R-05 | Nhánh mở rộng sau IV-82 đã trả; gỡ IV-81 | Chỉ đề xuất IV-81 6.000.000 | Chưa thực hiện |
| R-06 | Sau cả hai invoice đã trả trong nhánh | Không có số cần trả mới của hai invoice | Chưa thực hiện |
| R-07 | P1 mất phản hồi lúc 09:03 | Tra cứu mã gốc, không gửi lại cả lô | Chưa thực hiện |
| R-08 | P2 bị từ chối | IN-08 còn mở sau phục hồi phù hợp; giữ lịch sử | Chưa thực hiện |
| R-09 | PAY-08R | Chỉ P2R 1.000.000, tham chiếu P2, duyệt lại | Chưa thực hiện |
| R-10 | BK-82 nhận lại | Không thêm dòng ghi nợ/payment/clearing trùng | Chưa thực hiện |
| R-11 | Payment có, medium lỗi | Phục hồi đầu ra đúng đối tượng, không trả lại invoice | Chưa thực hiện |
| R-12 | Hai kênh hoặc hai người xử lý cùng phạm vi | Phát hiện/chặn xử lý chồng chéo theo thiết kế; không có chi trùng | Chưa thực hiện |

Với mỗi ca, lưu phiên bản SAP, môi trường, app/giao dịch, dữ liệu trước/sau, run date/ID, bộ lọc, log, số chứng từ và tham chiếu ngân hàng. Nếu chỉ phân tích tài liệu, ghi “đã xác định kỳ vọng”, không đánh dấu kết quả SAP đạt.

Các nhánh thử phải đặt lại dữ liệu hoặc tách môi trường/phạm vi có kiểm soát. Giữ dấu vết của reset, reversal và lần gửi bị từ chối; không xóa lịch sử để bảng kết quả trông đơn giản hơn.

## 15. Bài tập tự kiểm chứng

Tự trả lời trước khi đọc gợi ý. Bài 1 dùng nhánh mở rộng độc lập; các bài còn lại phân tích PAY-08 hoặc sai lệch giả lập được nêu rõ. Không cộng các kết quả vào nhau.

### Bài 1 — Lần mới lại có cả invoice đã trả

Trong nhánh chỉ khóa IV-81, IV-82 đã được trả thành công 4.000.000 và được clearing đúng. Sau khi gỡ block IV-81, proposal mới lại có cả IV-81 6.000.000 và IV-82 4.000.000.

1. Tổng proposal phù hợp phải là bao nhiêu?
2. Cần kiểm tra gì trước khi kết luận lỗi selection của SAP?
3. Có được tiếp tục vì tổng bằng tổng hai hóa đơn gốc không?

### Bài 2 — Gửi lại cả lô khi P1 mất phản hồi

09:03, P1 chưa rõ kết quả; P2 bị trả. Một người tạo lô mới gồm P1 mới 10.000.000 và P2 mới 1.000.000 với lý do “lô cũ chưa thành công”.

1. Quyết định nào chưa đủ căn cứ?
2. Cần làm gì với P1?
3. Lô thay thế hợp lệ theo ca phải gồm gì và cần các điều kiện nào?

### Bài 3 — Tổng yêu cầu gửi khác tổng tiền đã chi

PAY-08 có P1 10.000.000 và P2 1.000.000; PAY-08R có P2R 1.000.000. Kết quả đúng là P1 và P2R được ghi nợ, P2 bị từ chối.

1. Tổng tiền trên các yêu cầu gửi là bao nhiêu?
2. Tổng chi thành công duy nhất là bao nhiêu?
3. Vì sao không được xóa dòng P2 để làm hai tổng bằng nhau?

### Bài 4 — Báo cáo cộng thông báo sao kê lặp

Một báo cáo thử cộng BK-81 10.000.000, BK-82 1.000.000 và cùng thông báo BK-82 gửi lại thành thêm 1.000.000. Không có giao dịch ngân hàng mới nào ngoài hai dòng của ca.

1. Báo cáo đang phản ánh tổng chi bao nhiêu?
2. Sai lệch so với số kiểm soát là bao nhiêu?
3. Tiền cuối kỳ đúng là bao nhiêu nếu đầu kỳ 20.000.000 và thu khách 8.000.000?
4. Nếu công nợ NCC-08/VC-01 đều bằng 0, có thể bỏ qua lỗi báo cáo không?

### Bài 5 — Payment đã posted nhưng không có file

Một invoice đã được payment run xử lý và có payment document. Bước tạo payment medium bị lỗi. Người thao tác định reset invoice để chạy payment lần nữa.

1. Đã đủ cơ sở tạo payment mới chưa?
2. Cần xác định những trạng thái nào?
3. Hướng phục hồi nào cần xem xét trước?

## 16. Gợi ý đối chiếu

### Bài 1

Kỳ vọng proposal mới chỉ có **IV-81 6.000.000 VND**. Tổng 10.000.000 không đạt kỳ vọng của nhánh đã trả IV-82.

Trước khi quy lỗi selection, kiểm tra đang đọc đúng invoice, company code/năm và key date không; clearing IV-82 có còn hiệu lực hay đã bị reset; có invoice bản sao, proposal cũ hoặc phạm vi dữ liệu nhánh chưa được đặt lại không. Đối chiếu payment và bằng chứng chi thành công của IV-82. Không tiếp tục chỉ vì tổng bằng giá trị hóa đơn gốc.

### Bài 2

Chưa có căn cứ tạo P1 mới: mất phản hồi không chứng minh lệnh cũ thất bại. Giữ P1 và tra theo mã gốc; BK-81 lúc 09:10 xác nhận đã ghi nợ 10.000.000.

Theo ca, lô mới **PAY-08R chỉ có P2R 1.000.000**, tham chiếu P2. Trước đó phải giữ kết quả từ chối P2, xác nhận IN-08 còn nghĩa vụ và được phục hồi phù hợp nếu đã clearing, sửa mã VC-01, duyệt lại. Không thêm invoice mới và không đưa P1 vào lô thay thế.

### Bài 3

Tổng yêu cầu gửi là **12.000.000 VND**. Tổng chi thành công duy nhất là **11.000.000 VND**.

P2 bị từ chối là bằng chứng cần giữ để giải thích P2R. Xóa lịch sử sẽ che quan hệ giữa các lần thử, làm khó kiểm chứng hoặc điều tra trả trùng. Hai tổng đo hai đại lượng khác nhau nên không cần ép chúng bằng nhau.

### Bài 4

Báo cáo sai đang cộng thành **12.000.000 VND**, cao hơn số chi duy nhất **1.000.000 VND**. Tiền cuối kỳ đúng là **20.000.000 + 8.000.000 − 11.000.000 = 17.000.000 VND**.

Cần nhận diện thông báo BK-82 lặp và sửa cách tổng hợp/xử lý. Công nợ bằng 0 không chứng minh báo cáo ngân hàng đúng. Phải phân biệt một dòng được nhập/tổng hợp trùng với một giao dịch ngân hàng mới thực sự; ở đề bài này không có giao dịch ngân hàng mới.

### Bài 5

Chưa đủ cơ sở tạo payment mới. Cần kiểm tra payment/clearing đã ghi, medium/group có hay chưa, file đã được tạo hoặc gửi qua kênh khác không và trạng thái job nào bị lỗi.

Hướng xem xét trước là phục hồi **bước tạo payment medium của payment hiện hữu** theo chức năng hỗ trợ và phạm vi BCM/non-BCM đang áp dụng. Không mở lại invoice và tạo lệnh chi mới chỉ để khắc phục lỗi đầu ra.

Trong thực hành, hãy kết luận theo từng tiêu chí: dữ liệu gỡ block đúng, tập chọn lại đúng, kế toán đúng, kết quả ngân hàng đúng và không có tác động trùng. Nếu còn một lệnh chưa rõ kết quả, hồ sơ vẫn cần theo dõi; một tổng số tiền khớp chưa thay cho bằng chứng hoàn tất.
