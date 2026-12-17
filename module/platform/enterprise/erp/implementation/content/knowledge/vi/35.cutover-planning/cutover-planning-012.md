# Đo thời gian từng bước trong lần diễn tập và tính mốc quyết định cuối cùng còn đủ giờ quay lui

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Lập timeline cutover rehearsal với thời điểm bắt đầu/kết thúc, thời lượng, người phụ trách và bằng chứng của từng bước.
2. Phân biệt thời gian xử lý dự kiến, thời gian thực tế, thời gian xác minh và phần dự phòng.
3. Tính mốc quyết định go/no-go cuối cùng từ deadline mở hệ thống và tổng thời gian quay lui.
4. Đối chiếu số dư nguồn, dữ liệu đích, khoản mở và bảng cân đối thử để đánh giá kết quả chuyển đổi.
5. Nhận diện trường hợp tổng tiền và sổ cái vẫn cân nhưng khóa đối tượng bị ánh xạ sai.
6. Đưa ra quyết định hoãn, tiếp tục hoặc quay lui dựa trên bằng chứng và thời gian còn lại.
7. Tổ chức diễn tập độc lập, ghi nhật ký, bàn giao và xác nhận hệ thống sẵn sàng phục vụ.

Bài thuộc chương **Kế hoạch cutover** của module **ERP_IMPLEMENTATION**. Triển khai ERP bao gồm lập kế hoạch chuyển đổi, di chuyển và đối soát dữ liệu, phân quyền, tích hợp, kiểm thử liên phòng ban, nghiệm thu và hỗ trợ vận hành. Một kế hoạch cutover không chỉ là danh sách công việc theo giờ. Nhóm dự án phải đo thời gian từng bước, biết bước nào có thể chạy song song hoặc phụ thuộc, dành đủ thời gian xác minh và giữ lại một cửa sổ quay lui có thể thực hiện được. Nếu tiếp tục sửa dữ liệu quá lâu, dù có thể tạo ra một kết quả đúng, dự án vẫn có thể không còn đủ thời gian phục hồi và mở lại hệ thống trước deadline.

Nguyên tắc của bài là: **mốc quyết định cuối cùng được tính ngược từ deadline phục vụ và tổng thời gian quay lui, không được quyết định theo cảm giác hoặc chờ đến khi công việc sửa lỗi hoàn tất**. Kết quả dữ liệu, quyền, kết nối, khả năng phục hồi và nhân sự trực đều phải đạt điều kiện đã duyệt trước khi ban chỉ đạo cho phép mở hệ thống.

## 1. Cutover rehearsal và các mốc thời gian

### 1.1. Cutover rehearsal là gì?

Cutover rehearsal là lần diễn tập có kiểm soát các hoạt động sẽ diễn ra khi chuyển từ hệ thống cũ sang hệ thống mới. Nhóm dự án thực hiện theo trình tự gần với cutover thật, dùng dữ liệu và môi trường thử có thể đặt lại, ghi lại thời lượng thực tế và kiểm tra bằng chứng tại từng điểm kiểm soát.

Một rehearsal có thể bao gồm:

- Khóa giao dịch và dừng tác vụ hoặc giao diện có thể làm thay đổi dữ liệu nguồn.
- Chụp số dư, trạng thái và bằng chứng nguồn tại thời điểm chốt.
- Xác nhận bản phục hồi và khả năng khôi phục.
- Chuẩn hóa khóa, mapping và dữ liệu chủ.
- Nạp số dư, khoản mở và các đối tượng phụ thuộc.
- Đối chiếu dữ liệu nguồn với dữ liệu đích.
- Kiểm tra quyền, kết nối, tác vụ nền và giao dịch thử.
- Đưa ra quyết định go/no-go.
- Mở giao dịch, theo dõi sau cutover hoặc quay lui.

Rehearsal phải đo thời gian thực tế chứ không chỉ dùng thời lượng ước tính trong kế hoạch. Nếu một bước kéo dài hơn dự kiến, các bước sau và mốc quyết định có thể bị ảnh hưởng.

### 1.2. Các loại thời gian cần phân biệt

| Loại thời gian | Ý nghĩa | Ví dụ |
|---|---|---|
| Thời gian thực hiện | Thời gian thao tác của một bước | Chuẩn hóa và nạp dữ liệu mất 70 phút |
| Thời gian chờ/phụ thuộc | Thời gian đợi hệ thống, người duyệt hoặc tác vụ khác | Chờ batch hoàn tất hoặc chủ dữ liệu xác nhận |
| Thời gian xác minh | Thời gian kiểm tra kết quả sau khi thao tác | Đối chiếu khoản mở và bảng cân đối thử |
| Thời gian dự phòng | Khoảng dành cho sai lệch hoặc chậm trễ chưa dự kiến | 15 phút dự phòng trong cửa sổ rollback |
| Thời gian quay lui | Tổng thời gian khôi phục, xác minh và dự phòng | 45 + 15 + 15 = 75 phút |

Không gộp thời gian xác minh vào thời gian nạp dữ liệu. Một lệnh import kết thúc thành công không chứng minh dữ liệu đã đúng đối tượng, đúng số tiền và đúng tài khoản.

### 1.3. Deadline phục vụ và cửa sổ quay lui

Gọi:

- **D** là thời điểm hệ thống phải sẵn sàng phục vụ.
- **R** là tổng thời gian cần thiết để quay lui.
- **T** là mốc quyết định cuối cùng phải bắt đầu quay lui nếu không thể tiếp tục.

Công thức:

\[
T = D - R
\]

Trong đó:

\[
R = T_{\text{khôi phục}} + T_{\text{xác minh}} + T_{\text{dự phòng}}
\]

Mốc T là giới hạn cuối để bắt đầu quay lui và vẫn còn đủ thời gian cho các bước đã tính. Nếu quyết định sau T, dự án không còn đủ cửa sổ theo kế hoạch.

### 1.4. Phân biệt mốc quyết định và deadline hoàn tất sửa lỗi

Mốc quyết định không phải thời gian dự kiến sửa lỗi xong. Nhóm có thể còn khả năng hoàn tất sửa và chạy lại, nhưng nếu kết quả chỉ có sau mốc T thì việc tiếp tục sẽ tiêu hết thời gian cần thiết để quay lui.

Vì vậy, tại mỗi điểm kiểm soát, cần hỏi:

1. Kết quả hiện tại đã đủ điều kiện go chưa?
2. Nếu tiếp tục, thời điểm hoàn tất và xác minh dự kiến là lúc nào?
3. Nếu không đạt, còn đủ thời gian quay lui không?
4. Ai có thẩm quyền quyết định và bằng chứng nào phải có?

## 2. Dữ liệu và điều kiện của diễn tập CD-09

### 2.1. Phạm vi

Ca thực hành CD-09 dùng công ty CT09, tiền VND và giờ Việt Nam. Nguồn được chốt lúc **20:00 ngày 30/09/2026**. Đích là môi trường thử có thể đặt lại. Các giá trị trong bảng tính bằng **triệu đồng**, trừ khi ghi rõ số lượng hoặc đơn giá.

Hai phương án chuyển đổi có công cụ và nhật ký riêng. Không nạp lại bằng Migration Cockpit vào hệ thống đã chuyển đổi. Mỗi lượt phải có mã chạy, bằng chứng và trạng thái riêng để không trộn kết quả hoặc nạp chồng dữ liệu.

### 2.2. Danh sách đối tượng nguồn và khóa đích đúng

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Các khóa đích là khóa phải được xác nhận trước khi nạp. Không dùng tên hiển thị hoặc một phần mã khách hàng để thay thế khóa định danh ổn định.

### 2.3. Bảng cân đối thử nguồn

Bên Nợ:

- Phải thu: 80 + 50 = 130.
- Tồn kho: 60.
- Nguyên giá tài sản: 120.
- Tiền gửi: 40.
- **Tổng Nợ = 130 + 60 + 120 + 40 = 350 triệu đồng.**

Bên Có:

- Hao mòn lũy kế: 30.
- Phải trả: 70.
- Vốn: 250.
- **Tổng Có = 30 + 70 + 250 = 350 triệu đồng.**

Do đó, bảng cân đối thử cân ở mức **350 triệu đồng mỗi bên**.

Tài sản FA-01 có nguyên giá 120 và hao mòn lũy kế 30, nên giá trị còn lại là 90. Dòng tài sản trong bảng nguồn thể hiện giá trị còn lại; khi ghi sổ, không cộng thêm 90 vào bên Nợ ngoài nguyên giá 120 và hao mòn lũy kế 30 ở bên Có. Nếu cộng thêm 90, tổng Nợ sẽ sai.

Tương tự, khi các khoản mở AR/AP đã tạo số dư tài khoản đối chiếu, không nạp thêm số dư tổng tương ứng lần thứ hai. Phải xác định rõ số dư được tạo bởi subledger và số dư GL trước khi chạy import.

### 2.4. Các kiểm tra không được bỏ qua

Đối với từng khoản mở, kiểm tra đồng thời:

- Khóa nguồn và khóa đích.
- Đối tác/khách hàng/nhà cung cấp.
- Số chứng từ và loại chứng từ.
- Hạn thanh toán và trạng thái quá hạn.
- Số tiền, tiền tệ và số dư còn mở.
- Tài khoản đối chiếu và pháp nhân.
- Số lượng, đơn vị tính và vị trí kho đối với tồn.
- Nguyên giá, hao mòn và giá trị còn lại đối với tài sản.
- Sao kê và số dư đối chiếu đối với ngân hàng.

Không chấp nhận sai khóa, sai số lượng hoặc sai tiền ở bất kỳ khoản mở nào chỉ vì tổng toàn hệ thống vẫn bằng nhau.

## 3. Đo thời gian từng bước trong lượt R1

### 3.1. Timeline thực hiện

| Thời gian | Thời lượng | Công việc | Bằng chứng cần ghi |
|---|---:|---|---|
| 20:00–20:30 | 30 phút | Khóa giao dịch, dừng tác vụ/giao diện, chụp số dư nguồn và xác nhận bản phục hồi | Biên bản freeze, snapshot, backup/restore check |
| 20:30–21:40 | 70 phút | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo phụ thuộc | Log từng gói, manifest, số dòng thành công/từ chối |
| 21:40–22:10 | 30 phút | Đối chiếu R1 và phát hiện hai khóa khách hàng bị hoán đổi | Báo cáo chênh lệch theo đối tác/chứng từ |
| 22:10 | Mốc phát hiện | Ước lượng sửa mapping và chạy R2 mất 40 phút; xác minh lại mất 20 phút | Defect, estimate, người chịu trách nhiệm |

Từ 20:00 đến 22:10 đã sử dụng 130 phút. Riêng phần chuẩn hóa/nạp dữ liệu mất 70 phút và đối chiếu R1 mất 30 phút. Ghi riêng thời lượng từng bước để lần diễn tập sau biết chỗ nào cần cải thiện.

### 3.2. Lỗi khóa khách hàng ở R1

Ở lượt R1, bước chuẩn hóa sai đã rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ sau đó bị sửa tay nhưng ghép nhầm:

- AR-01 đáng lẽ thuộc BP-A, giá trị 80, lại được gán sang BP-B.
- AR-02 đáng lẽ thuộc BP-B, giá trị 50, lại được gán sang BP-A.

Sau khi nạp sai:

| Đối tác | Số dư đúng theo nguồn | Số dư R1 ở đích | Chênh lệch đích − nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | **−30** |
| BP-B | 50 | 80 | **+30** |
| **Tổng** | **130** | **130** | **0** |

Tổng phải thu vẫn là 130 triệu đồng và bảng cân đối thử vẫn cân. Tuy nhiên, số dư bị hoán đổi giữa hai khách hàng; khoản AR-01 quá hạn thuộc A-09 đã bị gán nhầm sang BP-B. Đây là lỗi dữ liệu nghiêm trọng dù tổng tiền không đổi.

### 3.3. Xử lý R1

1. Giữ nguyên nhật ký R1 và snapshot trước/sau.
2. Đánh dấu rõ hai dòng AR-01 và AR-02 bị ánh xạ sai.
3. Không xóa dấu vết hoặc sửa báo cáo R1 để biến kết quả thành đúng.
4. Sửa quy tắc chuẩn hóa và bảng mapping khóa.
5. Dùng thủ tục reset hoặc đảo hợp lệ trong môi trường thử.
6. Xác nhận hai khoản sai đã được đưa về trạng thái sạch trước khi chạy lại.
7. Chạy R2 với cùng đầu vào nguồn.
8. Đối chiếu từng khóa nguồn, đối tác, chứng từ, hạn thanh toán và số tiền.

Không nạp chồng hai khoản mới lên hai khoản đã nạp sai. Nếu reset/đảo chưa hoàn tất, phải dừng R2 để tránh nhân đôi số dư.

### 3.4. Nhánh kiểm thử riêng: thiếu trường bắt buộc của BP-B

Đây là nhánh thử lỗi độc lập, không cộng thêm vào kết quả R1 hoặc R2:

- Cố ý bỏ trường bắt buộc của BP-B.
- Chạy xử lý đối tượng phụ thuộc AR-02.
- Xác nhận đối tượng bị từ chối và có lý do rõ ràng.
- Không tự tạo BP-B với dữ liệu thiếu hoặc gán AR-02 sang BP-A.
- Bổ sung đầy đủ trường bắt buộc của BP-B.
- Nạp/xác nhận dữ liệu chủ trước.
- Gửi lại AR-02 đúng một lần với cùng tham chiếu nguồn.
- Đối chiếu kết quả và nhật ký lần từ chối/lần xử lý thành công.

Phạm vi lỗi có thể là một đối tượng hoặc một gói tùy cơ chế của công cụ. Bằng chứng phải thể hiện chính xác đối tượng nào bị từ chối; không suy đoán rằng toàn bộ batch đã thất bại nếu log không nói như vậy.

## 4. Tính mốc quyết định cuối cùng

### 4.1. Xác định thời gian quay lui

CD-09 quy định:

| Bước quay lui | Thời lượng |
|---|---:|
| Khôi phục | 45 phút |
| Xác minh sau khôi phục | 15 phút |
| Dự phòng | 15 phút |
| **Tổng thời gian quay lui** | **75 phút** |

Deadline đưa hệ thống đã xác minh trở lại phục vụ là **00:00 ngày 01/10/2026**.

### 4.2. Tính mốc quyết định

Áp dụng công thức:

\[
T = D - R
\]

Trong đó:

\[
D = 00{:}00 \text{ ngày 01/10}
\]

\[
R = 45 + 15 + 15 = 75 \text{ phút}
\]

Lùi 75 phút từ 00:00 ngày 01/10:

\[
T = 22{:}45 \text{ ngày 30/09}
\]

Vì vậy, **22:45 ngày 30/09/2026 là mốc quyết định cuối cùng**. Nếu không có đủ điều kiện go trước hoặc tại thời điểm này, phải bắt đầu quay lui để còn kịp phục vụ lúc 00:00.

### 4.3. Kiểm tra lịch nếu tiếp tục R2

Tại 22:10, nhóm ước lượng:

- Sửa mapping và chạy R2: 40 phút.
- Xác minh lại: 20 phút.
- Tổng: 60 phút.

Nếu bắt đầu ngay sau khi phát hiện lỗi lúc 22:10:

\[
22{:}10 + 40 + 20 = 23{:}10
\]

R2 chỉ được xác nhận lúc 23:10, muộn hơn mốc quyết định 22:45 là 25 phút. Khi đó chỉ còn 50 phút đến deadline 00:00, trong khi quay lui cần 75 phút. Không còn đủ thời gian phục hồi theo kế hoạch.

Do đó, không được tiếp tục chỉ với hy vọng R2 sẽ thành công. Trưởng vận hành báo không còn đủ cửa sổ dự phòng; chủ nghiệp vụ không ký số liệu R1; ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45. Không chờ đến 23:10.

### 4.4. Timeline quay lui nếu bắt đầu đúng 22:45

| Thời gian | Công việc | Thời lượng |
|---|---|---:|
| 22:45–23:30 | Khôi phục | 45 phút |
| 23:30–23:45 | Xác minh bản khôi phục | 15 phút |
| 23:45–00:00 | Dự phòng | 15 phút |
| **00:00** | **Hệ thống đã xác minh sẵn sàng theo deadline** | |

Nếu bắt đầu quay lui sau 22:45, thời gian dự phòng sẽ bị ăn mòn hoặc deadline bị trễ. Nếu khôi phục hoặc xác minh kéo dài hơn dự kiến, phải báo ngay ban chỉ đạo và cập nhật kế hoạch phục vụ; không được che giấu việc đã vượt cửa sổ.

### 4.5. Bảng quyết định go/no-go

| Câu hỏi tại mốc 22:45 | Kết quả R1 | Quyết định |
|---|---|---|
| Khóa đối tượng và số dư đã đúng chưa? | Chưa, AR-01/AR-02 bị hoán đổi | No-go |
| Chủ nghiệp vụ đã ký đối chiếu chưa? | Chưa ký R1 | No-go |
| R2 và xác minh có hoàn tất trước mốc quyết định không? | Dự kiến 23:10 | Không đủ thời gian |
| Còn đủ 75 phút quay lui không? | Chỉ còn 75 phút tại 22:45 | Phải bắt đầu quay lui |
| Ban chỉ đạo có quyết định hoãn không? | Có | Hoãn và khôi phục |

Mốc 22:45 là giới hạn cuối, không phải thời điểm nên bắt đầu chuẩn bị rollback. Nên chuẩn bị người, bản phục hồi và lệnh khôi phục sớm hơn để có thể hành động ngay khi quyết định được đưa ra.

## 5. Lần diễn tập độc lập tiếp theo — R2 đúng khóa

### 5.1. Điều kiện của lượt diễn tập mới

Ở lần diễn tập độc lập tiếp theo, R2 được chạy với mapping đã sửa và hoàn tất giao dịch thử trước **22:35**. Đây là một lượt mới có môi trường/dữ liệu được đặt lại và nhật ký riêng, không nối tiếp hoặc cộng dồn với R1 đã bị hoãn.

Nếu hoàn tất trước 22:35:

- Deadline phục vụ vẫn là 00:00 ngày 01/10.
- Thời gian còn lại tại 22:35 là 85 phút.
- Thời gian quay lui là 75 phút.
- Còn 10 phút đệm trước mốc bắt đầu quay lui 22:45.

Khoảng 10 phút này là phần đệm so với mốc quyết định cuối; không được tự ý dùng hết cho công việc mới nếu chưa đánh giá lại rủi ro.

### 5.2. Điều kiện để phê duyệt

Hoàn tất R2 trước 22:35 là điều kiện về thời gian, chưa đủ để tự động go-live. Chỉ được phê duyệt khi tất cả điều kiện sau được xác nhận:

- Số dư và khoản mở đúng theo từng đối tác, chứng từ, hạn thanh toán và tài khoản.
- Tồn kho đúng số lượng, đơn vị, kho và giá trị.
- Tài sản đúng nguyên giá, hao mòn và giá trị còn lại.
- Số dư ngân hàng khớp sao kê.
- Bảng cân đối thử cân và không có số dư tổng bị nạp trùng.
- Phân quyền đúng vai trò và phạm vi.
- Kết nối tích hợp, giao diện và tác vụ nền hoạt động.
- Khả năng phục hồi đã được kiểm chứng.
- Nhân sự trực, người quyết định và đầu mối nghiệp vụ sẵn sàng.
- Trưởng tài chính, trưởng kho và trưởng vận hành ký phần trách nhiệm.
- Ban chỉ đạo ký quyết định cuối.

Nếu một điều kiện trọng yếu chưa được xác nhận, kết quả vẫn là no-go dù thời gian R2 đạt yêu cầu.

### 5.3. Kiểm tra sau R2 trong bản sao

Trong bản sao sau R2, thực hiện giao dịch thu thử 20 triệu đồng cho AR-01:

| Đối tượng | Trước giao dịch thử | Sau thu 20 triệu |
|---|---:|---:|
| BP-A / AR-01 | 80 | 60 |
| BP-B / AR-02 | 50 | 50 |
| NH-01 | 40 | 60 |

Đây là giao dịch thử sau khi chuyển đổi trong bản sao. Nó chứng minh khoản thu được phân bổ đúng AR-01 và tiền gửi tăng tương ứng 20 triệu. **Loại giao dịch thử này khỏi biên bản số dư tại thời điểm chốt 20:00 ngày 30/09.** Không sửa lại snapshot nguồn để cộng khoản thu sau chốt.

## 6. Các kiểm soát dữ liệu và thứ tự nạp

### 6.1. Chuẩn hóa khóa trước khi nạp

Trước khi chạy:

1. Giữ nguyên khóa nguồn gốc.
2. Tạo mapping một-một từ khóa nguồn sang khóa đích.
3. Kiểm tra các mã có thể trùng sau khi chuẩn hóa.
4. Không loại bỏ phần phân biệt có ý nghĩa trong mã đối tác.
5. Đối chiếu tên, loại đối tượng và thuộc tính nhận diện độc lập.
6. Lưu phiên bản mapping và người phê duyệt.

R1 cho thấy tổng tiền có thể cân nhưng khóa sai. Vì vậy, kiểm tra tổng không thay thế kiểm tra từng đối tượng.

### 6.2. Nạp theo phụ thuộc

Thứ tự thực tế phụ thuộc công cụ và mô hình dữ liệu, nhưng cần thể hiện các phụ thuộc tối thiểu:

- Dữ liệu chủ đối tác và tài khoản phải tồn tại trước khoản mở tương ứng.
- Mapping pháp nhân, kho, vị trí, vật tư và đơn vị tính phải đúng trước khi nạp tồn.
- Hồ sơ tài sản và cấu trúc kế toán phải sẵn sàng trước khi đối chiếu tài sản.
- Tài khoản ngân hàng và số dư phải được đối chiếu với sao kê.
- Khoản mở AR/AP phải liên kết được với đối tác, chứng từ, hạn thanh toán và tài khoản đối chiếu.

Nếu đối tượng phụ thuộc bị từ chối, giữ lỗi riêng, sửa dữ liệu chủ và gửi lại đúng đối tượng phụ thuộc một lần theo cơ chế chống trùng.

### 6.3. Đối chiếu số dư và khoản mở

Với CD-09, kiểm tra:

| Nhóm | Giá trị phải xác nhận | Khóa/chi tiết bắt buộc |
|---|---:|---|
| AR | 130 | BP-A 80 và BP-B 50, hạn thanh toán đúng |
| AP | 70 | BP-C, chưa thanh toán |
| Tồn kho | 60 | 100 chiếc tại PL1/K01/M01/L01, đơn giá 600.000 |
| Tài sản | 90 giá trị còn lại | TS-01, nguyên giá 120, hao mòn 30 |
| Ngân hàng | 40 | NH-01, khớp sao kê |
| Trial balance | Nợ 350, Có 350 | Không nạp trùng số dư control account |

Đối chiếu cả số lượng, giá trị, đối tượng và trạng thái. Đừng chỉ so tổng số dòng hoặc tổng tiền.

### 6.4. Kiểm tra giao dịch thu 20 triệu

Sau R2, giao dịch thử thu 20 triệu cho AR-01 phải:

- Giảm AR-01/BP-A từ 80 xuống 60.
- Giữ AR-02/BP-B ở 50.
- Tăng NH-01 từ 40 lên 60.
- Có chứng từ thu và tham chiếu đúng AR-01.
- Không làm thay đổi số dư tại mốc chốt 20:00.

Nếu BP-A giảm nhưng BP-B cũng thay đổi, cần kiểm tra lại mapping hoặc phân bổ. Nếu ngân hàng tăng khác 20 triệu, kiểm tra tiền tệ, phí hoặc bút toán liên quan trước khi kết luận.

## 7. Quản lý giao dịch ngoại tuyến OFF-09

### 7.1. Xác định thời điểm phát sinh

Đơn ngoại tuyến OFF-09 phát sinh lúc **21:55**, sau thời điểm khóa nguồn 20:00. Vì vậy, OFF-09 không thuộc ảnh chụp số dư nguồn tại 20:00 và không được cộng vào biên bản số dư mở.

### 7.2. Nhập lại sau khi mở giao dịch

Sau khi hệ thống được chọn mở giao dịch:

1. Ghi nhận OFF-09 trong sổ theo dõi giao dịch ngoại tuyến.
2. Kiểm tra mã đơn và tham chiếu để xác định chưa được nhập ở hệ thống đích.
3. Nhập OFF-09 đúng một lần vào hệ thống được chọn.
4. Ghi nhận người nhập, thời điểm và mã giao dịch đích.
5. Đối chiếu trạng thái và số tiền theo chứng từ.
6. Đánh dấu hoàn tất để tránh nhập lại lần nữa.

Không nhập OFF-09 vào snapshot mở đầu và cũng không bỏ quên đơn sau khi hệ thống hoạt động trở lại. Đây là giao dịch phát sinh trong thời gian gián đoạn, cần được xử lý sau khi mở lại theo quy trình đã duyệt.

## 8. Kế hoạch quay lui và xác nhận phục hồi

### 8.1. Điều kiện kích hoạt

Kích hoạt no-go/rollback khi:

- Sai khóa đối tượng hoặc sai số dư khoản mở.
- Số lượng, giá trị hoặc tài khoản không đối chiếu được.
- Bảng cân đối thử không cân hoặc có số dư GL bị nạp trùng.
- Quyền truy cập hoặc phân quyền trọng yếu chưa đúng.
- Kết nối, giao diện hoặc tác vụ nền chưa sẵn sàng.
- Khả năng phục hồi không được xác nhận.
- Không còn đủ thời gian để hoàn tất và xác minh trước mốc quyết định.
- Chủ nghiệp vụ không ký số liệu hoặc ban chỉ đạo không phê duyệt.

Không được hạ mức lỗi dữ liệu trọng yếu chỉ vì deadline gần đến. Deadline là giới hạn vận hành, không phải lý do để bỏ qua tính đúng đắn.

### 8.2. Các bước quay lui

1. Ban chỉ đạo xác nhận quyết định hoãn/no-go.
2. Dừng các thao tác chuyển đổi và ngăn giao dịch mới vào đích chưa được phê duyệt.
3. Thực hiện khôi phục theo bản phục hồi đã xác nhận.
4. Ghi thời điểm bắt đầu/kết thúc và người thực hiện.
5. Xác minh khả năng truy cập và tính toàn vẹn sau khôi phục.
6. Đối chiếu số dư nguồn và trạng thái hệ thống được phục hồi.
7. Dùng phần dự phòng cho sai lệch phát hiện trong xác minh.
8. Thông báo các đơn vị nghiệp vụ và người dùng về trạng thái phục vụ.

Khôi phục kỹ thuật không tự động xử lý các giao dịch đã phát sinh trong thời gian thử. Cần xác định rõ hệ thống nào là nguồn có thẩm quyền sau rollback và cách xử lý giao dịch ngoại tuyến hoặc thông điệp đang chờ.

### 8.3. Xác nhận hệ thống phục hồi

Sau khi khôi phục:

- Đăng nhập bằng tài khoản kiểm tra đã duyệt.
- Kiểm tra giao diện và dịch vụ trọng yếu.
- Xác nhận tác vụ nền và tích hợp ở trạng thái kiểm soát.
- Đối chiếu số dư và trạng thái giao dịch tại nguồn.
- Xác nhận không phát sinh giao dịch trùng từ lần rehearsal.
- Lưu biên bản restore, kết quả xác minh và thời điểm sẵn sàng.

Nếu không thể xác nhận trước deadline, báo ban chỉ đạo và cập nhật kế hoạch phục vụ. Không ghi “đã rollback thành công” chỉ vì lệnh restore kết thúc mà chưa xác minh.

## 9. Vai trò, mốc ký và hồ sơ bàn giao

### 9.1. Trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Trưởng tài chính | Ký đối chiếu công nợ, số dư và sổ cái |
| Trưởng kho | Ký số lượng, đơn vị, vị trí và giá trị tồn |
| Trưởng vận hành | Xác nhận timeline, khả năng phục hồi và readiness vận hành |
| Data/Migration Owner | Quản lý mapping, log nạp, lỗi và kết quả R1/R2 |
| Application/Integration Owner | Xác nhận kết nối, giao diện và tác vụ nền |
| Security/Access Owner | Xác nhận phân quyền và tài khoản vận hành |
| Test/Cutover Manager | Điều phối timeline, ghi thời lượng, checkpoint và bằng chứng |
| Ban chỉ đạo | Quyết định go/no-go/hoãn và ký quyết định cuối |

### 9.2. Hồ sơ phải lưu

- Mã lượt chạy và phương án/công cụ được sử dụng.
- Thời điểm bắt đầu/kết thúc từng bước.
- Snapshot nguồn lúc 20:00 và bằng chứng khóa giao dịch.
- Mã bản phục hồi và kết quả kiểm tra khôi phục.
- Bản mapping trước/sau, khóa sai và khóa đúng.
- Log R1, báo cáo chênh lệch và defect.
- Bằng chứng reset/đảo hợp lệ trước R2.
- Log R2, manifest, số dòng thành công/từ chối.
- Báo cáo đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản.
- Bảng cân đối thử, đối chiếu kho, tài sản và ngân hàng.
- Kết quả kiểm tra quyền, kết nối và tác vụ nền.
- Timeline rollback và quyết định ban chỉ đạo.
- Bằng chứng nhập OFF-09 đúng một lần sau mở hệ thống.
- Chữ ký của trưởng tài chính, trưởng kho, trưởng vận hành và ban chỉ đạo.

Phân biệt biên bản quyết định của dự án với nhật ký kỹ thuật và xác nhận nghiệp vụ. Ba loại bằng chứng bổ trợ nhau, không thay thế nhau.

## 10. Bộ kiểm thử và tiêu chí nghiệm thu

### 10.1. Bộ kiểm thử tối thiểu

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **CUT-01** | Chốt nguồn lúc 20:00 ngày 30/09 | Có snapshot và biên bản freeze |
| **CUT-02** | Đo bước freeze 20:00–20:30 | Ghi đúng 30 phút và bằng chứng |
| **CUT-03** | Đo chuẩn hóa/nạp 20:30–21:40 | Ghi đúng 70 phút và manifest |
| **CUT-04** | Đo đối chiếu R1 21:40–22:10 | Ghi đúng 30 phút và kết quả |
| **CUT-05** | Chuẩn hóa A-09 và B-09 | Không làm mất phần phân biệt của khóa |
| **CUT-06** | Tái hiện mapping R1 bị hoán đổi | Phát hiện BP-A −30, BP-B +30 |
| **CUT-07** | Kiểm tra tổng AR sau R1 | Tổng vẫn 130 nhưng không được coi là đạt |
| **CUT-08** | Reset/đảo R1 trước R2 | Không nạp chồng khoản mở |
| **CUT-09** | Chạy R2 cùng đầu vào | Mỗi khóa nguồn có đúng một dòng đúng đích |
| **CUT-10** | Thiếu trường bắt buộc BP-B | Đối tượng phụ thuộc bị từ chối có lý do |
| **CUT-11** | Sửa BP-B và gửi lại AR-02 | Nạp master trước, gửi lại một lần, đối chiếu đúng |
| **CUT-12** | Đối chiếu bảng cân đối thử | Nợ 350 = Có 350 triệu đồng |
| **CUT-13** | Đối chiếu tài sản FA-01 | Nguyên giá 120, hao mòn 30, còn lại 90; không cộng trùng 90 |
| **CUT-14** | Đối chiếu ST-01 | 100 chiếc × 600.000 = 60 triệu tại đúng vị trí |
| **CUT-15** | Đối chiếu BK-01 | NH-01 bằng 40 triệu và khớp sao kê |
| **CUT-16** | Tính thời gian quay lui | 45 + 15 + 15 = 75 phút |
| **CUT-17** | Tính mốc quyết định | 00:00 trừ 75 phút = 22:45 ngày 30/09 |
| **CUT-18** | Ước lượng R2 từ 22:10 | Xác minh lúc 23:10, không đủ cửa sổ quay lui |
| **CUT-19** | Quyết định tại 22:45 khi R1 chưa đạt | No-go, hoãn và bắt đầu khôi phục |
| **CUT-20** | Diễn tập độc lập R2 hoàn tất trước 22:35 | Còn ít nhất 10 phút đệm trước mốc 22:45 |
| **CUT-21** | Kiểm tra readiness trước go | Số dư, quyền, kết nối, phục hồi và nhân sự đều được xác nhận |
| **CUT-22** | Thu 20 triệu cho AR-01 trong bản sao sau R2 | BP-A còn 60, BP-B còn 50, NH-01 tăng 40 lên 60 |
| **CUT-23** | Đối chiếu giao dịch thu thử với snapshot | Không cộng giao dịch sau chốt vào số dư 20:00 |
| **CUT-24** | Nhập đơn ngoại tuyến OFF-09 | Sau mở hệ thống, nhập đúng một lần |
| **CUT-25** | Kiểm tra hai phương án/công cụ | Mỗi phương án có log riêng; không nạp lại Migration Cockpit vào hệ thống đã chuyển đổi |
| **CUT-26** | Kiểm tra chữ ký bàn giao | Tài chính, kho, vận hành và ban chỉ đạo ký đúng trách nhiệm |

### 10.2. Tiêu chí nghiệm thu

Một lần diễn tập cutover đạt yêu cầu khi:

- Timeline có thời lượng thực tế và bằng chứng cho từng bước.
- Deadline phục vụ và tổng thời gian rollback đã được xác nhận.
- Mốc quyết định cuối được tính đúng và có người chịu trách nhiệm.
- Mapping đúng theo từng khóa, đối tác, chứng từ, hạn thanh toán và tài khoản.
- Số lượng và giá trị tồn kho khớp.
- Tài sản được đối chiếu đúng nguyên giá, hao mòn và giá trị còn lại.
- Số dư ngân hàng khớp sao kê.
- Bảng cân đối thử cân nhưng vẫn được kiểm tra theo từng đối tượng, không chỉ theo tổng.
- Không có khoản mở hoặc số dư GL bị nạp trùng.
- Lỗi R1 được giữ bằng chứng, reset/đảo hợp lệ và R2 chạy sạch.
- Nhánh thiếu trường bắt buộc được từ chối và tải lại đúng thứ tự.
- Go/no-go dựa trên số liệu, quyền, kết nối, khả năng phục hồi và nhân sự.
- OFF-09 được xử lý sau mở hệ thống đúng một lần và không làm sai snapshot 20:00.
- Hồ sơ bàn giao có chữ ký đúng trách nhiệm và nhật ký đầy đủ.

### 10.3. Quy tắc ra quyết định

- **Go:** dữ liệu đúng theo từng đối tượng; tất cả kiểm soát trọng yếu đạt; giao dịch thử và kết nối hoàn tất; còn đủ thời gian phục hồi; các owner ký và ban chỉ đạo phê duyệt.
- **No-go/hoãn:** còn sai lệch khóa/số dư, thiếu bằng chứng, chưa xác minh quyền/kết nối, không đủ nhân sự hoặc kết quả chỉ hoàn tất sau mốc quyết định.
- **Rollback:** được bắt đầu trước hoặc tại mốc cuối đã tính để còn đủ thời gian khôi phục, xác minh và dự phòng.

Không có trạng thái “go có điều kiện” cho một sai lệch dữ liệu trọng yếu chưa được xử lý. Nếu có điều kiện chấp nhận ngoại lệ, phải được quy định trước, có owner và phê duyệt rõ ràng; không tự đặt ngoại lệ tại thời điểm cutover.

## 11. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ lập timeline dự kiến, không đo thực tế | Không biết thời gian thật của từng bước | Ghi timestamp và thời lượng cho từng workstream |
| Quên thời gian xác minh | Đánh giá quá lạc quan thời điểm hoàn tất | Tách execution và verification |
| Không tính thời gian dự phòng | Một chậm trễ nhỏ làm trễ deadline | Đưa contingency vào rollback duration |
| Quyết định theo thời gian sửa lỗi | Mất cửa sổ quay lui | Tính ngược deadline từ tổng thời gian rollback |
| Chỉ đối chiếu tổng tiền | Không phát hiện khoản mở gán sai khách hàng | Đối chiếu theo đối tác, chứng từ và hạn thanh toán |
| Coi trial balance cân là đủ | Sai mapping vẫn có thể cân | Kiểm tra khóa, số lượng, giá trị và GL |
| Cộng giá trị còn lại tài sản lần nữa | Ghi tăng tài sản sai | Phân biệt nguyên giá, hao mòn và giá trị còn lại |
| Nạp khoản mở và số dư tổng hai lần | Nhân đôi control account | Xác định nguồn tạo số dư subledger/GL |
| Nạp R2 chồng lên R1 | Tạo số dư hoặc chứng từ trùng | Reset/đảo hợp lệ và xác nhận trạng thái sạch |
| Nạp lại hệ thống đã chuyển đổi bằng công cụ khác | Làm lẫn dữ liệu và nhật ký phương án | Giữ công cụ và log riêng theo phương án |
| Đưa giao dịch ngoại tuyến vào snapshot trước chốt | Sai số dư mở đầu | Theo dõi riêng và nhập đúng một lần sau mở |
| Chờ đến khi hết thời gian mới rollback | Không đủ thời gian phục hồi và xác minh | Chuẩn bị rollback trước mốc quyết định |

## 12. Bài tập thực hành và tự đối chiếu

### Bài 1 — Tính mốc quyết định cuối

Deadline phục vụ là 00:00 ngày 01/10. Quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng.

**Yêu cầu:** Tính tổng thời gian quay lui và mốc quyết định cuối cùng.

**Tự đối chiếu:** Tổng quay lui = 45 + 15 + 15 = **75 phút**. Lùi 75 phút từ 00:00 ngày 01/10 được **22:45 ngày 30/09**. Nếu không đạt điều kiện go trước hoặc tại mốc này, phải bắt đầu rollback.

### Bài 2 — Quyết định tại R1

R1 được đối chiếu từ 21:40 đến 22:10 và phát hiện AR-01/AR-02 bị hoán đổi. Sửa mapping và chạy R2 cần 40 phút; xác minh cần 20 phút.

**Yêu cầu:** Xác định thời điểm R2 được xác minh và quyết định tại mốc 22:45.

**Tự đối chiếu:** 22:10 + 40 + 20 = **23:10**. Tại 22:45 chỉ còn 75 phút đến deadline; R2 dự kiến xong muộn hơn mốc quyết định 25 phút. Không còn đủ 75 phút quay lui nếu tiếp tục. Ban chỉ đạo phải hoãn và bắt đầu khôi phục trước hoặc tại 22:45, không chờ 23:10.

### Bài 3 — Vì sao tổng AR vẫn đúng nhưng R1 sai?

Nguồn có AR-01/BP-A = 80 và AR-02/BP-B = 50. R1 nạp AR-01 sang BP-B và AR-02 sang BP-A.

**Yêu cầu:** Tính số dư đích và chênh lệch theo đối tác.

**Tự đối chiếu:** BP-A nhận 50 thay vì 80, chênh **−30**. BP-B nhận 80 thay vì 50, chênh **+30**. Tổng vẫn 130 nên trial balance có thể cân, nhưng khoản AR-01 quá hạn đã thuộc sai khách hàng. R1 không được ký.

### Bài 4 — Kiểm tra trial balance và tài sản

Bên Nợ gồm AR 130, tồn kho 60, nguyên giá tài sản 120 và tiền 40. Bên Có gồm hao mòn 30, AP 70 và vốn 250. FA-01 có giá trị còn lại 90.

**Yêu cầu:** Kiểm tra cân đối và giải thích cách xử lý giá trị tài sản.

**Tự đối chiếu:** Nợ = 130 + 60 + 120 + 40 = **350**. Có = 30 + 70 + 250 = **350**. Giá trị còn lại = 120 − 30 = **90**; không cộng thêm 90 vào bên Nợ vì nguyên giá và hao mòn đã được phản ánh.

### Bài 5 — Diễn tập độc lập và giao dịch sau mở

Trong lần diễn tập mới, R2 đúng khóa và giao dịch thử hoàn tất trước 22:35. Sau mở hệ thống, phải nhập OFF-09 phát sinh lúc 21:55. Trong bản sao sau R2, thu thử 20 triệu cho AR-01.

**Yêu cầu:** Xác định điều kiện go, số dư sau giao dịch thử và cách xử lý OFF-09.

**Tự đối chiếu:** Trước deadline còn 85 phút, rollback cần 75 phút nên còn 10 phút đệm trước mốc 22:45. Chỉ go khi số dư, phân quyền, kết nối, phục hồi, nhân sự và chữ ký đều đạt. Thu 20 triệu làm BP-A/AR-01 còn 60, BP-B/AR-02 còn 50, NH-01 tăng từ 40 lên 60. Đây là giao dịch sau chốt nên loại khỏi snapshot 20:00. OFF-09 được nhập đúng một lần sau khi hệ thống được mở giao dịch.

## Ghi nhớ

Đo thời gian cutover phải tách thời gian thực hiện, chờ, xác minh và dự phòng. Với deadline 00:00 và thời gian quay lui 75 phút, mốc quyết định cuối là **22:45**. R1 có thể cân tổng 130 triệu nhưng vẫn sai vì AR-01 và AR-02 bị hoán đổi giữa BP-A và BP-B; do đó phải đối chiếu theo từng khóa, đối tác, chứng từ và hạn thanh toán. Chỉ phê duyệt lần diễn tập độc lập khi R2 đúng, số dư, quyền, kết nối, khả năng phục hồi và nhân sự đều được xác nhận. Giao dịch sau thời điểm chốt như OFF-09 phải được theo dõi riêng và nhập đúng một lần sau mở hệ thống. **Không đánh đổi cửa sổ quay lui hoặc tính đúng dữ liệu để kịp một mốc thời gian.**
