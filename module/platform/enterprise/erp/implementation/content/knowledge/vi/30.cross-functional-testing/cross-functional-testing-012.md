# Kiểm thử giao dịch bán đồng thời qua quầy và kênh trực tuyến với một đơn vị tồn cuối

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết kế kiểm thử liên phòng ban cho hai kênh bán cùng yêu cầu một đơn vị hàng cuối tại cùng kho.
2. Phân biệt tồn vật lý, số lượng đã giữ chỗ và số lượng khả dụng; kiểm tra bất biến tồn kho trong suốt giao dịch.
3. Kiểm tra tính nguyên tử của thao tác giữ chỗ để không phân bổ cùng một đơn vị cho hai đơn.
4. Theo dõi trạng thái xuyên suốt từ POS, kênh trực tuyến, ERP, quản lý tồn kho, kho vận và thanh toán.
5. Kiểm tra xử lý yêu cầu đồng thời, gửi lại thông điệp, timeout, hủy đơn và cấp lại hàng chờ.
6. Thu thập bằng chứng để xác định kênh thắng, kênh chờ, số lần giữ chỗ và số lần xuất kho.
7. Xây dựng tiêu chí nghiệm thu chứng minh không bán vượt tồn, không trừ kho hoặc thu tiền hai lần.

Bài thuộc chương **Kiểm thử liên phòng ban** của module **ERP_IMPLEMENTATION**. Trong triển khai ERP, một đơn bán có thể được tạo tại quầy POS hoặc trên website/ứng dụng trực tuyến, nhưng hai kênh thường dùng chung tồn kho và cùng gọi dịch vụ ERP hoặc hệ thống quản lý đơn hàng. Khi chỉ còn một đơn vị hàng, hai kênh có thể cùng hiển thị còn hàng và cùng yêu cầu giữ chỗ. Nếu kiểm tra tồn và ghi nhận giữ chỗ không được thực hiện như một thao tác nguyên tử, cả hai đơn có thể được chấp nhận dù chỉ có một đơn vị. Hậu quả lan qua bán hàng, kho, giao nhận, thanh toán, chăm sóc khách hàng và kế toán.

Mục tiêu kiểm thử là chứng minh một đơn vị tồn cuối chỉ được cấp cho một đơn tại một thời điểm; kênh còn lại nhận trạng thái chờ rõ ràng và không được giao, nhận tại quầy hoặc thu tiền khi chưa có hàng. Mỗi lượt thử phải có dữ liệu khởi tạo riêng để kết quả không bị ảnh hưởng bởi lượt trước.

## 1. Bối cảnh nghiệp vụ và phạm vi kiểm thử

### 1.1. Hai kênh bán, một nguồn tồn

Luồng POS tại quầy thường gồm:

**POS tạo yêu cầu bán → kiểm tra tồn khả dụng → giữ chỗ → xác nhận thanh toán theo quy trình → xuất kho/giao hàng → cập nhật đơn và tồn.**

Luồng trực tuyến thường gồm:

**Website/ứng dụng nhận đơn → OMS/API chuyển đơn → ERP kiểm tra tồn khả dụng → giữ chỗ → xác nhận đơn → thanh toán theo chính sách → kho soạn và giao → cập nhật trạng thái.**

Hai luồng có thể đi qua các ứng dụng khác nhau nhưng phải dùng cùng quy tắc phân bổ tồn tại kho K01. Không được để POS và website tự giữ hai bộ số tồn độc lập rồi đồng bộ muộn mà không có kiểm soát chống bán vượt tồn.

### 1.2. Dữ kiện của ca thực hành

Ca kiểm thử dùng công ty TM01, kho K01 và hàng HH-08:

| Thuộc tính | Giá trị ban đầu |
|---|---|
| Kho | K01 |
| Mã hàng | HH-08 |
| Tồn vật lý | 1 chiếc |
| Đã giữ chỗ | 0 chiếc |
| Tồn khả dụng | 1 chiếc |
| Cho phép tồn âm | Không |
| Yêu cầu POS | POS-08, 1 chiếc |
| Yêu cầu trực tuyến | WEB-08, 1 chiếc |
| Thời điểm hai yêu cầu | 09:00 |

POS-08 và WEB-08 là hai đơn độc lập, mỗi đơn yêu cầu đúng 1 chiếc HH-08. Không có giữ chỗ trước đó. Ca thực hành không cung cấp giá bán, thuế hoặc phương thức thanh toán; vì vậy không tự đặt số tiền hay giả định một phương thức thu tiền cụ thể.

### 1.3. Các trạng thái tồn kho cần phân biệt

- **Tồn vật lý (on hand):** số lượng đang có tại kho.
- **Đã giữ chỗ (reserved):** số lượng đã được phân bổ cho đơn nhưng chưa xuất kho.
- **Tồn khả dụng (available):** số lượng còn có thể cấp cho đơn mới.

Trong ca này, khi không có giữ chỗ hoặc cam kết nào khác:

**Tồn khả dụng = Tồn vật lý − Đã giữ chỗ.**

Trước khi có đơn: 1 − 0 = 1 chiếc. Sau khi một đơn được giữ chỗ: 1 − 1 = 0 chiếc. Khi xuất kho cho đơn thắng: tồn vật lý giảm còn 0 và giữ chỗ được giải phóng/tiêu thụ theo quy trình, tồn khả dụng vẫn là 0.

Không đồng nhất giữ chỗ với xuất kho. Khi mới giữ chỗ, hàng vẫn nằm trong tồn vật lý; chỉ số lượng khả dụng thay đổi.

### 1.4. Phạm vi liên phòng ban

| Thành phần | Trách nhiệm trong kiểm thử |
|---|---|
| POS | Tạo đơn, gửi yêu cầu giữ chỗ, nhận kết quả và ngăn gửi lặp tạo thêm giao dịch |
| Website/ứng dụng | Tiếp nhận đơn, hiển thị còn hàng/chờ bổ sung và cập nhật trạng thái |
| OMS/API/tích hợp | Chuyển yêu cầu, correlation ID, phản hồi và retry |
| ERP Sales | Quản lý đơn bán và trạng thái xác nhận |
| Inventory | Kiểm tra tồn khả dụng, giữ chỗ, giải phóng và ghi nhận xuất kho |
| Warehouse | Chỉ soạn/xuất theo reservation hợp lệ |
| Payment | Chỉ thu/capture theo điều kiện nghiệp vụ đã xác nhận; không thu tiền đơn đang chờ hàng |
| Customer Service | Nhận diện đơn thắng, đơn chờ, hủy và thông báo khách |
| Finance/Accounting | Đối chiếu chứng từ bán, xuất kho và hạch toán theo luồng đã cấu hình |

Kiểm thử phải đi xuyên qua các thành phần liên quan. Một phản hồi “đặt hàng thành công” ở website chưa đủ nếu ERP chưa giữ chỗ; một đơn POS hiển thị thành công chưa đủ nếu kho đã xuất cùng đơn vị cho một đơn khác.

## 2. Điều kiện tiên quyết và dữ liệu kiểm thử

### 2.1. Thiết lập môi trường

Trước khi chạy:

1. Chọn môi trường SIT/UAT được phép dùng cho kiểm thử.
2. Xác nhận POS, website/OMS, ERP và dịch vụ tồn kho đang trỏ cùng môi trường thử.
3. Xác nhận kho K01 và mã HH-08 được mapping thống nhất giữa các hệ thống.
4. Tắt hoặc cô lập các luồng tự động có thể bổ sung, điều chuyển hoặc xuất hàng trong lúc chạy.
5. Xác nhận không có đơn, reservation, picking hoặc giao dịch tồn kho khác đang giữ HH-08 tại K01.
6. Kiểm tra cấu hình không cho tồn âm.
7. Ghi baseline và snapshot dữ liệu trước test.

Không dùng endpoint, tài khoản thanh toán hoặc kho production cho bài kiểm thử. Nếu môi trường dùng dữ liệu đã được chia sẻ, phải xác định owner và cửa sổ để tránh nhóm khác thay đổi tồn trong lúc chạy.

### 2.2. Dữ liệu đầu vào

| Đối tượng | Giá trị |
|---|---|
| Công ty | TM01 |
| Kho | K01 |
| Hàng hóa | HH-08 |
| Đơn POS | POS-08 |
| Đơn online | WEB-08 |
| Số lượng mỗi đơn | 1 chiếc |
| Tồn vật lý đầu kỳ | 1 chiếc |
| Reservation đầu kỳ | 0 chiếc |
| Tồn khả dụng đầu kỳ | 1 chiếc |
| Thời điểm yêu cầu | 09:00 |

Đảm bảo POS-08 và WEB-08 có mã đơn, mã dòng và request/idempotency key riêng. Khi gửi lại cùng một yêu cầu, phải dùng lại khóa nghiệp vụ của chính đơn đó; không tạo một đơn mới để thay thế việc retry.

### 2.3. Kiểm tra trạng thái sạch trước mỗi lượt

Trước khi chạy từng nhánh, xác nhận:

- Tồn vật lý HH-08 tại K01 = 1.
- Reservation đang hoạt động = 0.
- Tồn khả dụng = 1.
- POS-08 và WEB-08 chưa có reservation, picking, issue hoặc trạng thái hoàn tất từ lần thử trước.
- Không có giao dịch đang chờ xử lý trong queue liên quan đến hai đơn.
- Không có thông điệp retry hoặc job đồng bộ cũ có thể tác động đến dữ liệu.

**Reset dữ liệu sau mỗi phép thử.** Lượt POS thắng và lượt WEB thắng là hai lần chạy độc lập; không cộng đơn, reservation hoặc xuất kho của hai lượt thành một kết quả.

## 3. Thiết kế đồng thời và quy tắc phân bổ

### 3.1. Hai yêu cầu có thể đến gần như cùng lúc

Hai kênh có thể đọc cùng snapshot tồn khả dụng bằng 1 chiếc trước khi một kênh ghi reservation. Nếu mỗi kênh tự kiểm tra rồi tự cập nhật mà không có cơ chế đồng bộ, cả hai đều có thể nhận kết quả “còn hàng”.

Ví dụ lỗi:

1. POS đọc available = 1.
2. WEB đọc available = 1 trước khi POS ghi giữ chỗ.
3. POS giữ 1 chiếc.
4. WEB cũng giữ 1 chiếc dựa trên kết quả đọc cũ.
5. Hệ thống có 2 reservation cho 1 chiếc.

Đây là lỗi race condition. Kiểm thử phải chứng minh thao tác kiểm tra và giữ chỗ được bảo vệ tại điểm ghi nhận có thẩm quyền.

### 3.2. Nguyên tắc giữ chỗ nguyên tử

Thao tác giữ chỗ cần bảo đảm:

- Kiểm tra số lượng khả dụng và ghi reservation trong cùng một transaction hoặc cơ chế đồng bộ tương đương.
- Hai yêu cầu cùng tranh một đơn vị không thể cùng commit thành công.
- Một request đã thành công khi retry không tạo reservation thứ hai.
- Request thua cuộc nhận trạng thái hết hàng/chờ bổ sung rõ ràng.
- Dữ liệu cache ở từng kênh không được ghi đè kết quả đã xác nhận tại nguồn tồn.
- Không cho phép số lượng khả dụng âm.

Tùy nền tảng, có thể dùng row lock, atomic update có điều kiện, optimistic concurrency/version hoặc cơ chế reservation service. Bài kiểm thử tập trung vào kết quả nghiệp vụ và tính nguyên tử, không phụ thuộc một công nghệ cụ thể.

### 3.3. Xác định người thắng

Trong lần chạy thứ nhất, hệ thống thử commit giữ chỗ cho POS-08 trước; POS-08 là đơn thắng và WEB-08 chờ bổ sung. Trong lần chạy độc lập thứ hai, reset dữ liệu rồi thử commit WEB-08 trước; kết quả đảo bên.

Hai yêu cầu cùng có thời điểm nghiệp vụ 09:00. Cần lưu thêm timestamp nhận, thời điểm bắt đầu xử lý và thời điểm commit reservation để xác định thứ tự thực tế. Không tự suy ra người thắng chỉ từ timestamp hiển thị đến phút hoặc từ thứ tự dòng trong log.

Nếu doanh nghiệp có quy tắc ưu tiên kênh hoặc tie-breaker riêng, phải ghi thành yêu cầu và kiểm thử theo quy tắc đó. Ca thực hành này xác định người thắng theo yêu cầu được commit reservation trước trong từng lượt thử.

### 3.4. Bất biến phải giữ

Trong suốt quá trình:

- Reservation đang hoạt động không vượt quá tồn vật lý có thể phân bổ.
- Tồn khả dụng không âm.
- Một dòng đơn chỉ có tối đa một reservation còn hiệu lực cho số lượng đã được duyệt.
- Một reservation không thể bị tiêu thụ/xuất kho hai lần.
- Đơn thua cuộc không có picking, issue hoặc trạng thái đã giao.
- Retry cùng request không làm tăng reservation, issue hoặc số lượng đã bán.

Nếu hệ thống có thêm hàng giữ cho đơn khác, hàng lỗi hoặc tồn đang điều chuyển, công thức khả dụng phải trừ các phần cam kết đó. Ca này cố định các phần khác bằng 0 để cô lập tranh chấp một đơn vị.

## 4. Lượt kiểm thử A — POS-08 giữ chỗ trước

### 4.1. Trình tự thực hiện

1. Reset K01 về 1 chiếc HH-08 vật lý, 0 reservation và 1 khả dụng.
2. Gửi POS-08 và WEB-08 lúc 09:00, mỗi đơn yêu cầu 1 chiếc.
3. Cho thao tác giữ chỗ POS-08 commit trước.
4. Chờ phản hồi giữ chỗ của cả hai kênh.
5. Gửi lại cùng yêu cầu giữ chỗ POS-08 với cùng khóa nghiệp vụ.
6. Xác nhận trạng thái đơn và tồn kho trước khi xuất.
7. Thực hiện xuất kho POS-08 đúng một lần.
8. Đọc lại tồn kho, reservation, chứng từ xuất và trạng thái WEB-08.

### 4.2. Kết quả mong đợi

| Mốc | POS-08 | WEB-08 | Tồn vật lý | Đã giữ chỗ | Khả dụng |
|---|---|---|---:|---:|---:|
| Trước yêu cầu | Chưa giữ | Chưa giữ | 1 | 0 | 1 |
| Sau khi POS commit | Đã giữ 1 | Chờ bổ sung | 1 | 1 | 0 |
| Sau khi gửi lại POS-08 | Vẫn một reservation | Vẫn chờ bổ sung | 1 | 1 | 0 |
| Sau khi xuất POS-08 một lần | Đã xuất 1 | Vẫn chờ bổ sung | 0 | 0 | 0 |

WEB-08 không được giao, không được khách nhận tại quầy và chưa được thu tiền trong lượt này. POS-08 chỉ có một reservation và một lần xuất kho cho 1 chiếc HH-08.

### 4.3. Kiểm tra gửi lại POS-08

Khi gửi lại cùng request:

- Hệ thống nhận diện cùng đơn/dòng và idempotency key.
- Trả lại reservation đã có hoặc trạng thái hiện tại của POS-08.
- Không tạo reservation mới.
- Không tăng reserved quantity từ 1 lên 2.
- Không tạo thêm chứng từ xuất kho.
- Không phát lại thông báo “đã giữ thêm một chiếc” như một giao dịch mới.

Nếu request retry có cùng mã đơn nhưng payload khác số lượng hoặc mã hàng, phải trả xung đột/validation error theo hợp đồng; không âm thầm thay đổi reservation hiện hữu.

## 5. Lượt kiểm thử B — WEB-08 giữ chỗ trước

### 5.1. Reset và chạy độc lập

Đây là lượt thử mới, không tiếp tục trên dữ liệu sau khi POS-08 đã xuất:

1. Reset tồn vật lý K01 về 1 chiếc HH-08.
2. Xóa/đóng dữ liệu thử trước theo quy trình reset được phê duyệt; xác nhận reservation = 0.
3. Xác nhận tồn khả dụng = 1 và không có issue/picking đang mở.
4. Gửi lại hai yêu cầu POS-08 và WEB-08 lúc 09:00.
5. Cho WEB-08 commit giữ chỗ trước.
6. Xác nhận POS-08 chờ bổ sung.
7. Gửi lại cùng yêu cầu WEB-08 để kiểm tra idempotency.
8. Sau khi xác nhận reservation hợp lệ, thực hiện xuất/giao WEB-08 theo luồng kho đã cấu hình.

### 5.2. Kết quả mong đợi

| Mốc | WEB-08 | POS-08 | Tồn vật lý | Đã giữ chỗ | Khả dụng |
|---|---|---|---:|---:|---:|
| Trước yêu cầu | Chưa giữ | Chưa giữ | 1 | 0 | 1 |
| Sau khi WEB commit | Đã giữ 1 | Chờ bổ sung | 1 | 1 | 0 |
| Sau khi gửi lại WEB-08 | Vẫn một reservation | Vẫn chờ bổ sung | 1 | 1 | 0 |
| Sau khi xuất WEB-08 một lần | Đã xuất/giao 1 | Vẫn chờ bổ sung | 0 | 0 | 0 |

Kết quả đảo bên so với lượt A: WEB-08 được cấp hàng; POS-08 không được xuất hoặc bán vượt tồn. Không cộng kết quả của lượt A và lượt B vì dữ liệu đã được reset giữa hai lượt.

## 6. Lượt kiểm thử C — Hủy đơn thắng trước khi xuất

### 6.1. Mục tiêu

Kiểm tra reservation được giải phóng đúng một lần và đơn đang chờ chỉ được cấp hàng sau khi reservation cũ đã được giải phóng. Nhánh này chạy độc lập với hai lượt thắng POS/WEB.

### 6.2. Trình tự

1. Reset dữ liệu về tồn vật lý 1, reservation 0, khả dụng 1.
2. Gửi hai yêu cầu POS-08 và WEB-08 lúc 09:00.
3. Cho một đơn thắng giữ chỗ 1 chiếc; đơn còn lại ở trạng thái chờ bổ sung.
4. Hủy đơn thắng trước khi xuất kho.
5. Xác nhận reservation cũ được giải phóng đúng 1 chiếc.
6. Kiểm tra tồn vật lý vẫn là 1, reserved = 0, available = 1.
7. Cấp reservation mới cho đơn đang chờ theo chính sách phân bổ.
8. Gửi lại thông điệp hủy của đơn thắng để kiểm tra không giải phóng thêm lần nữa.

### 6.3. Kết quả mong đợi

- Hủy trước xuất không làm giảm tồn vật lý.
- Reservation của đơn thắng chuyển sang Released/Cancelled và chỉ giải phóng một đơn vị.
- Đơn chờ chỉ được nhận hàng sau khi việc giải phóng đã commit.
- Reservation mới gắn với đúng đơn chờ.
- Sau khi cấp reservation cho đơn chờ: tồn vật lý vẫn là 1, reserved = 1, available = 0; đơn chờ chuyển sang Reserved.
- Gửi lại thông điệp hủy không làm available tăng lên 2.
- Không có chứng từ xuất kho cho đơn đã hủy.
- Không có thu tiền/capture cho đơn chờ trước khi được cấp hàng.

Không dùng quy tắc giải phóng reservation cho đơn đã xuất kho. Hủy sau xuất cần quy trình trả hàng/nhập lại riêng; đó không phải nhánh của ca này.

## 7. Kiểm thử liên kết các hệ thống

### 7.1. Ma trận kiểm thử đầu-cuối

| Bước | POS | Website/OMS | ERP Sales | Inventory/Warehouse | Payment |
|---|---|---|---|---|---|
| Gửi yêu cầu | Tạo POS-08 | Tạo WEB-08 | Nhận đơn | Nhận yêu cầu giữ | Chưa thu đơn chờ |
| Kiểm tra tồn | Hiển thị kết quả | Hiển thị kết quả | Kiểm tra trạng thái | Tính available tại K01 | Chờ kết quả |
| Giữ chỗ | Nhận reservation hoặc chờ | Nhận reservation hoặc chờ | Cập nhật đơn | Commit một reservation | Chỉ xử lý theo trạng thái được phép |
| Retry | Gửi lại cùng key | Gửi lại cùng key | Tra cứu đơn hiện có | Không tạo reservation mới | Không tạo lệnh thu mới |
| Xuất kho | Xác nhận hoàn tất tại quầy | Cập nhật giao hàng | Đổi trạng thái đơn | Issue đúng một lần | Đối chiếu giao dịch theo đơn thắng |
| Hủy trước xuất | Cập nhật hủy | Cập nhật hủy | Hủy đơn thắng | Release reservation một lần | Không thu đơn chờ |

Tên trạng thái và cơ chế thanh toán thực tế tùy giải pháp ERP/POS/OMS. Dự án cần map chúng về một state model chung để tránh một kênh hiểu “accepted” là đã có hàng trong khi kênh khác hiểu là chỉ mới nhận yêu cầu.

### 7.2. Hợp đồng trạng thái giữa các kênh

Nên định nghĩa tối thiểu các trạng thái nghiệp vụ:

- **Received:** hệ thống nhận yêu cầu.
- **Pending allocation:** đang chờ kiểm tra/phân bổ tồn.
- **Reserved:** đã giữ chỗ thành công.
- **Waiting replenishment:** không được cấp hàng, đang chờ bổ sung.
- **Ready to fulfill:** có reservation hợp lệ và đủ điều kiện xử lý tiếp.
- **Issued/Fulfilled:** hàng đã xuất hoặc hoàn thành giao theo chứng từ.
- **Cancelled/Released:** đơn hủy và reservation đã được giải phóng.

Technical ACK chỉ xác nhận thông điệp tới nơi nhận; không được dùng thay trạng thái Reserved. Website không nên báo “đã có hàng” chỉ vì API nhận đơn thành công.

### 7.3. Tích hợp và thông điệp lặp

Mỗi yêu cầu và phản hồi cần lưu:

- Channel/source: POS hoặc WEB.
- Order ID và order line ID.
- Request/message ID và idempotency key.
- Correlation ID.
- SKU, kho, đơn vị tính và số lượng.
- Thời điểm nguồn gửi, thời điểm nhận và thời điểm commit.
- Reservation ID và trạng thái cuối.
- Mã lỗi hoặc lý do chờ.

Nếu timeout xảy ra sau khi ERP đã commit reservation, kênh gửi lại phải tra cứu theo idempotency key. Không tạo một đơn mới chỉ vì chưa nhận phản hồi. Nếu thông điệp đến muộn, kiểm tra version/state trước khi áp dụng để tránh làm lùi trạng thái đơn.

### 7.4. Thanh toán và thông báo

Với đơn thua cuộc:

- Không giao hàng hoặc cho khách nhận tại quầy.
- Không capture/thu tiền khi đơn vẫn chờ bổ sung.
- Nếu thiết kế thanh toán có bước authorization trước, phải có quy tắc hủy/void authorization khi không cấp được hàng; kiểm thử theo hợp đồng thanh toán thực tế.
- Thông báo phải phản ánh đúng trạng thái chờ, không báo xác nhận có hàng.

Với đơn thắng, chỉ tiếp tục bước thu tiền và hoàn tất theo quy trình thanh toán đã cấu hình sau khi reservation hợp lệ. Bài thực hành không quy định số tiền hoặc phương thức thanh toán nên không tự thêm dữ kiện đó.

## 8. Dữ liệu, bằng chứng và khả năng tái lập

### 8.1. Bằng chứng cần thu thập

Mỗi lượt chạy nên lưu:

- Test run ID, môi trường, build và baseline cấu hình.
- Snapshot tồn trước và sau.
- Log request/response của POS và WEB.
- Order ID, line ID, message ID, idempotency key và correlation ID.
- Timestamp nhận, xử lý và commit reservation.
- Reservation ID, số lượng và trạng thái.
- Chứng từ picking/issue hoặc bằng chứng không phát sinh.
- Trạng thái payment và bằng chứng không thu tiền đơn chờ.
- Thông báo hiển thị ở từng kênh.
- Audit log của thao tác hủy và giải phóng.

Không chỉ chụp màn hình tồn kho cuối cùng. Cần có lịch sử sự kiện để chứng minh không có thời điểm cả hai đơn cùng được giữ chỗ.

### 8.2. Bảng đối chiếu tồn kho

Với mỗi thời điểm kiểm tra, lập bảng:

| Thời điểm | Tồn vật lý | Reservation đang hiệu lực | Khả dụng | Đơn sở hữu reservation |
|---|---:|---:|---:|---|
| Trước yêu cầu | 1 | 0 | 1 | Không có |
| Sau commit đầu tiên | 1 | 1 | 0 | POS-08 hoặc WEB-08 |
| Sau retry cùng request | 1 | 1 | 0 | Không đổi |
| Sau issue của đơn thắng | 0 | 0 | 0 | Không còn |
| Sau cancel trước issue, nhánh C | 1 | 0 | 1 | Không có trước khi cấp cho đơn chờ |

Nếu báo cáo tồn của POS, website và ERP khác nhau, đối chiếu thời điểm snapshot, cache age, mapping kho/SKU và trạng thái reservation. Số hiển thị có thể trễ, nhưng điểm ghi nhận reservation phải ngăn phân bổ vượt tồn.

### 8.3. Không làm nhiễm dữ liệu giữa các lượt

Trước lượt B và C, reset trạng thái theo quy trình được phê duyệt. Không dùng kết quả xuất kho của lượt A làm đầu vào cho lượt B. Ghi riêng run ID và snapshot ID để báo cáo không cộng dồn số đơn hoặc số lượng của các nhánh độc lập.

## 9. Ma trận kiểm thử và tiêu chí nghiệm thu

### 9.1. Bộ test tối thiểu

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **CFT-01** | Khởi tạo K01 có 1 HH-08, chưa giữ chỗ | Physical 1, reserved 0, available 1 |
| **CFT-02** | POS-08 và WEB-08 cùng yêu cầu lúc 09:00, POS commit trước | POS giữ 1; WEB chờ |
| **CFT-03** | Kiểm tra tồn ngay sau POS reservation | Physical 1, reserved 1, available 0 |
| **CFT-04** | Retry cùng yêu cầu POS-08 | Không tạo reservation thứ hai |
| **CFT-05** | Xuất POS-08 | Chỉ một issue; physical 0 |
| **CFT-06** | Kiểm tra WEB-08 sau khi POS thắng | Không giao, không nhận tại quầy, chưa thu tiền |
| **CFT-07** | Reset và cho WEB-08 commit trước | WEB giữ 1; POS chờ |
| **CFT-08** | Retry cùng yêu cầu WEB-08 | Không tạo reservation thứ hai |
| **CFT-09** | Xuất/giao WEB-08 trong lượt B | Chỉ một issue; physical 0 |
| **CFT-10** | Hủy đơn thắng trước xuất | Release đúng 1, physical vẫn 1 |
| **CFT-11** | Cấp hàng cho đơn chờ sau release | Đơn chờ giữ được 1 sau khi release commit |
| **CFT-12** | Retry thông điệp hủy | Không release lần thứ hai |
| **CFT-13** | Hai request cùng đọc snapshot available = 1 | Chỉ một request commit reservation |
| **CFT-14** | Timeout sau khi reservation đã commit | Retry tra cứu kết quả cũ, không giữ thêm |
| **CFT-15** | Hai kênh hiển thị tồn cache cũ | Điểm commit vẫn chặn oversell và trả trạng thái chính xác |
| **CFT-16** | Gửi thông điệp trạng thái cũ sau khi đơn đã Reserved/Issued | Không làm lùi trạng thái |
| **CFT-17** | Kênh thua cuộc cố gửi lệnh picking/issue | Bị chặn do không có reservation |
| **CFT-18** | Đơn chờ được kiểm tra thanh toán | Không capture/thu tiền khi chưa có hàng |
| **CFT-19** | Mapping SKU/kho khác giữa POS và WEB | Phát hiện mapping sai; không phân bổ nhầm kho |
| **CFT-20** | Kiểm tra audit trail toàn bộ lượt | Truy được request, reservation, issue, cancel và người thực hiện |

### 9.2. Tiêu chí nghiệm thu

Kịch bản đạt khi:

- Mỗi lượt thử bắt đầu với 1 chiếc vật lý, 0 reservation và 1 chiếc khả dụng.
- Hai đơn độc lập cùng yêu cầu 1 chiếc nhưng chỉ một đơn được giữ chỗ.
- Đơn thắng và đơn chờ được xác định đúng theo thứ tự commit của lượt thử.
- Sau giữ chỗ, physical = 1, reserved = 1, available = 0.
- Gửi lại request của đơn thắng không làm tăng reservation.
- Đơn thắng chỉ được xuất đúng một lần; sau xuất physical = 0.
- Đơn thua không được picking, issue, giao, nhận tại quầy hoặc thu tiền khi còn chờ.
- Lượt reset với WEB thắng cho kết quả đối xứng.
- Hủy trước xuất giải phóng đúng một đơn vị; retry hủy không giải phóng lặp.
- Đơn chờ chỉ được cấp hàng sau khi release của đơn thắng đã commit.
- Không có tồn âm, reservation trùng hoặc chứng từ xuất kho trùng.
- Có đủ log và snapshot để tái lập thứ tự xử lý và giải thích kết quả.

### 9.3. Điều kiện dừng và báo lỗi

Dừng lượt test và ghi defect nếu:

- Cả POS-08 và WEB-08 đều nhận reservation thành công.
- Available hoặc physical trở thành số âm.
- Có hai reservation hiệu lực cho cùng đơn vị tồn cuối.
- Đơn thua được xuất/giao hoặc bị thu tiền khi chưa có hàng.
- Retry tạo thêm reservation hoặc issue.
- Hủy trước xuất làm giảm tồn vật lý.
- Hủy lặp giải phóng nhiều hơn một chiếc.
- Trạng thái hiển thị giữa kênh và ERP không thể đối chiếu bằng log.

Không sửa trực tiếp số tồn để làm test PASS. Ghi lại snapshot, request, log và cấu hình tại thời điểm lỗi; sau đó reset theo quy trình để chạy lại.

## 10. Phân công trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| POS Owner | Xác nhận luồng bán tại quầy, retry và trạng thái hiển thị |
| E-commerce/OMS Owner | Xác nhận luồng đơn trực tuyến, hàng chờ và thông báo |
| Sales Process Owner | Xác nhận quy tắc chấp nhận, chờ, hủy và hoàn tất đơn |
| Inventory Owner | Xác nhận tồn vật lý, reservation, available và không tồn âm |
| Warehouse Owner | Xác nhận picking/issue chỉ theo reservation hợp lệ |
| Integration Owner | Kiểm tra request, response, idempotency, correlation và thông điệp đến muộn |
| Payment Owner | Xác nhận điều kiện authorization/capture/void theo trạng thái đơn |
| Test Manager | Điều phối hai lượt độc lập, reset, baseline và bằng chứng |
| Data/Environment Owner | Bảo đảm dữ liệu sạch, môi trường đúng và không có tác vụ khác tác động |
| Finance/Controller | Đối chiếu chứng từ bán, tồn và hạch toán nếu nằm trong phạm vi test |

Không để một nhóm tự kết luận toàn bộ luồng chỉ dựa trên màn hình của kênh mình. POS, WEB, Inventory và Warehouse phải xác nhận cùng một trạng thái nghiệp vụ.

## 11. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ kiểm tra tồn ở giao diện từng kênh | Hai kênh cùng thấy còn hàng và cùng bán | Kiểm tra tại điểm commit reservation |
| Coi giữ chỗ là xuất kho | Số tồn vật lý bị trừ quá sớm | Theo dõi on hand, reserved và available riêng |
| Cho phép tồn âm để đơn đi tiếp | Che giấu lỗi đồng bộ và oversell | Giữ chính sách không tồn âm trong test |
| Retry tạo đơn/reservation mới | Một khách có thể chiếm nhiều lần cùng một chiếc | Idempotency theo order/line/request |
| Chỉ kiểm tra trạng thái cuối | Không phát hiện hai reservation đã tồn tại tạm thời | Thu log và snapshot theo từng sự kiện |
| Kênh thua vẫn cho thanh toán | Thu tiền khi không thể giao hàng | Chặn payment theo trạng thái allocation |
| Hủy đơn nhưng không release reservation | Hàng bị khóa dù đơn đã hủy | Release một lần và đối soát available |
| Gửi lại hủy làm release nhiều lần | Tồn khả dụng tăng sai | Idempotency cho cancel/release |
| Dùng chung dữ liệu giữa các lượt | Kết quả POS thắng ảnh hưởng lượt WEB thắng | Reset và tách run ID |
| Chỉ kiểm thử một kênh | Bỏ sót tranh chấp cross-channel | Chạy POS và WEB đồng thời |

## 12. Bài tập thực hành và tự đối chiếu

### Bài 1 — POS giữ chỗ trước

K01 có 1 chiếc HH-08 vật lý, 0 reservation và 1 khả dụng. POS-08 và WEB-08 cùng yêu cầu 1 chiếc lúc 09:00. Hệ thống commit POS-08 trước. Sau đó gửi lại yêu cầu POS-08 và xuất POS-08 một lần.

**Yêu cầu:** Ghi trạng thái hai đơn và số lượng physical/reserved/available trước yêu cầu, sau giữ chỗ, sau retry và sau xuất.

**Tự đối chiếu:** Ban đầu 1/0/1. Sau POS commit: 1/1/0; POS-08 Reserved, WEB-08 Waiting replenishment. Sau retry: vẫn 1/1/0. Sau xuất POS-08: physical 0, reserved 0, available 0. WEB-08 không được giao, nhận tại quầy hoặc thu tiền.

### Bài 2 — WEB giữ chỗ trước

Reset dữ liệu về cùng baseline: K01 có 1 chiếc HH-08, không có reservation. Hai yêu cầu POS-08 và WEB-08 cùng đến lúc 09:00; lần này WEB-08 commit trước.

**Yêu cầu:** Xác định đơn thắng, đơn chờ và kết quả sau khi xuất đơn thắng.

**Tự đối chiếu:** WEB-08 giữ 1; POS-08 chờ bổ sung. Sau giữ chỗ physical 1, reserved 1, available 0. Retry WEB-08 không đổi số lượng. Khi xuất/giao WEB-08 một lần, physical 0, reserved 0, available 0. Đây là lượt độc lập sau reset, không cộng với Bài 1.

### Bài 3 — Hủy trước xuất

Một đơn thắng đã giữ chỗ 1 chiếc nhưng bị hủy trước khi kho xuất. Đơn còn lại đang chờ bổ sung. Thông điệp hủy được gửi hai lần.

**Yêu cầu:** Trình bày trạng thái tồn và cách cấp lại hàng.

**Tự đối chiếu:** Hủy giải phóng đúng 1 reservation; physical vẫn 1, reserved 0, available 1. Sau khi release commit, đơn chờ mới được cấp reservation. Thông điệp hủy lặp không làm available tăng lên 2 và không tạo chứng từ xuất kho.

### Bài 4 — Phát hiện lỗi race condition

POS và WEB cùng đọc available = 1. Hai kênh đều trả thông báo còn hàng trước khi ghi reservation. Sau đó mỗi kênh ghi một reservation cho 1 chiếc.

**Yêu cầu:** Xác định lỗi và bằng chứng cần thu.

**Tự đối chiếu:** Lỗi race condition do kiểm tra tồn và ghi reservation không nguyên tử. Thu timestamp đọc/commit, request ID, reservation ID, snapshot tồn, log transaction và trạng thái hai đơn. Kết quả đúng chỉ có một reservation commit; cần sửa cơ chế đồng bộ ở điểm ghi nhận có thẩm quyền.

### Bài 5 — Retry sau timeout

POS-08 gửi request, ERP đã commit reservation nhưng phản hồi bị mất. POS gửi lại cùng yêu cầu với cùng khóa nghiệp vụ.

**Yêu cầu:** Hệ thống cần trả kết quả nào và những tác động nào không được lặp?

**Tự đối chiếu:** Tra cứu và trả lại trạng thái/reservation hiện có của POS-08. Không tạo reservation mới, không tăng reserved quantity, không tạo issue mới và không gửi thêm một xác nhận bán như giao dịch mới. Nếu payload retry khác nội dung ban đầu, trả xung đột hoặc validation error.

## Ghi nhớ

Khi POS và kênh trực tuyến cùng yêu cầu một đơn vị tồn cuối, kiểm thử phải xác nhận **một điểm giữ chỗ có thẩm quyền, một reservation thắng và một đơn chờ**. Tồn vật lý, số đã giữ và số khả dụng phải được theo dõi riêng; giữ chỗ không phải xuất kho. Retry phải idempotent, hủy trước xuất phải giải phóng đúng một đơn vị và đơn chờ chỉ được cấp sau khi release hoàn tất. Hai lượt POS thắng và WEB thắng phải được reset và chạy độc lập. **Chỉ nghiệm thu khi không có bán vượt tồn, reservation trùng, xuất kho lặp hoặc thu tiền cho đơn chưa được cấp hàng, đồng thời có log chứng minh toàn bộ thứ tự xử lý.**
