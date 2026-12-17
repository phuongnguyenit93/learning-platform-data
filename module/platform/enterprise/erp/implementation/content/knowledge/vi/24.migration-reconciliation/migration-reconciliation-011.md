# Kiểm tra lô nạp đủ số dòng và tổng tiền nhưng sai đối tác do trùng khóa ánh xạ

## 1. Vì sao tổng tiền cân vẫn có thể là một lần migration thất bại?

Một lô migration có thể nạp đủ số dòng, tổng giá trị bằng nguồn và trial balance vẫn cân, nhưng dữ liệu nghiệp vụ đã bị gán sai đối tác. Tình huống thường gặp là bước chuẩn hóa mã làm mất phần phân biệt của khóa nguồn: hai khách hàng A-09 và B-09 cùng bị rút thành 09. Bảng crosswalk sau đó ghép nhầm hai khoản phải thu. Tổng AR vẫn là 130 triệu đồng, số dòng vẫn là hai, nhưng khoản quá hạn thuộc sai khách hàng. Nếu chỉ kiểm tra count và total, lỗi có thể lọt sang production, làm sai aging, nhắc nợ, hạn mức tín dụng, báo cáo và hành động thu hồi tiền.

Trong module **ERP_IMPLEMENTATION**, bài học này tập trung vào kiểm tra đối soát theo nhiều chiều để phát hiện lỗi gán sai đối tác dù số dòng và tổng tiền không đổi. Nội dung nối migration, chuẩn hóa khóa, crosswalk, open items, số dư đầu kỳ, kiểm thử, cutover và quyết định vận hành.

Sau bài học, người học có thể:

1. Giải thích vì sao count, tổng tiền và trial balance cân chưa đủ chứng minh dữ liệu đúng.
2. Đối chiếu theo source ID, target partner, chứng từ, hạn thanh toán, tài khoản, số tiền và trạng thái.
3. Phát hiện lỗi trùng khóa do chuẩn hóa quá mức hoặc bỏ namespace.
4. Tính và diễn giải chênh lệch theo đối tác với quy ước target trừ source.
5. Giữ bằng chứng lượt chạy lỗi R1, sửa crosswalk và diễn tập lại R2 mà không nạp chồng.
6. Quyết định tiếp tục, hoãn hay quay lui dựa trên thời gian kiểm chứng và cửa sổ phục hồi.
7. Kiểm soát giao dịch ngoại tuyến phát sinh trong thời gian freeze và bàn giao trách nhiệm sau mở hệ thống.

**Đầu ra cần có** là bảng đối soát nhiều chiều, danh sách lỗi mapping, crosswalk đã sửa và được duyệt, nhật ký R1/R2, kết quả thử tải lại, quyết định go/no-go, biên bản khôi phục và danh sách theo dõi sau mở hệ thống.

## 2. Bộ dữ liệu diễn tập CD-09

### 2.1. Phạm vi và giả định

Công ty CT09 dùng VND. Múi giờ là giờ Việt Nam. Chốt nguồn lúc **20:00 ngày 30/09/2026**. Đích là môi trường thử có thể đặt lại. Tất cả giá trị trong các bảng dưới đây tính bằng **triệu đồng**, trừ khi ghi rõ đơn vị khác.

Bộ dữ liệu dùng để kiểm tra di chuyển đối tượng khi triển khai mới hoặc đối chiếu trước và sau chuyển đổi hệ thống. Hai phương án có công cụ và nhật ký riêng; không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi. Mỗi lần chạy phải có run ID, môi trường và nhật ký riêng để không nhầm kết quả hoặc tạo số dư trùng.

### 2.2. Danh sách đối tượng và số dư nguồn

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị (triệu VND) | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn tại cutoff |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn tại cutoff |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

### 2.3. Bảng cân đối thử nguồn

Bên Nợ:

| Khoản mục | Số tiền (triệu VND) |
|---|---:|
| Phải thu | 130 |
| Tồn kho | 60 |
| Nguyên giá tài sản cố định | 120 |
| Tiền gửi | 40 |
| **Tổng Nợ** | **350** |

Bên Có:

| Khoản mục | Số tiền (triệu VND) |
|---|---:|
| Hao mòn lũy kế | 30 |
| Phải trả | 70 |
| Vốn | 250 |
| **Tổng Có** | **350** |

Tổng Nợ và tổng Có đều là **350 triệu VND**. Giá trị còn lại của tài sản FA-01 là 90 triệu (120 nguyên giá trừ 30 hao mòn lũy kế). Dòng 90 triệu trong bảng đối tượng là giá trị còn lại để nhận diện tài sản; **không ghi thêm 90 triệu vào sổ cái** ngoài nguyên giá 120 và hao mòn lũy kế 30. Nếu nạp khoản mở đã tạo số dư tài khoản đối chiếu thì không nạp thêm số dư tổng tương ứng.

## 3. Lỗi cần tái hiện: chuẩn hóa làm trùng khóa đối tác

### 3.1. Khóa nguồn phải giữ được phần phân biệt

Hai khách hàng có mã A-09 và B-09. Ở lượt R1, bước chuẩn hóa sai đã rút cả hai mã thành khóa 09. Khi tạo hoặc sửa bảng ánh xạ thủ công, hai khoản phải thu bị ghép nhầm:

| Khóa nguồn | Đối tác nguồn | Đối tác đích đúng | Đối tác đích thực tế R1 | Số tiền |
|---|---|---|---|---:|
| AR-01 | A-09 | BP-A | BP-B | 80 |
| AR-02 | B-09 | BP-B | BP-A | 50 |

Đây là lỗi hoán đổi đối tác, không phải thiếu hoặc thừa giao dịch. Cả hai dòng đều được nạp, nhưng sai khách hàng.

### 3.2. Vì sao kiểm tra tổng tiền không phát hiện?

Tổng phải thu nguồn:

\[
80 + 50 = 130\ \text{triệu VND}
\]

Tổng phải thu R1:

\[
80 + 50 = 130\ \text{triệu VND}
\]

Số dòng nguồn và đích đều là hai. Tổng AR và trial balance vẫn có thể cân vì chỉ có hai đối tác bị hoán đổi; tổng giá trị không thay đổi.

### 3.3. Chênh lệch theo đối tác

Quy ước của bài là:

\[
\text{Chênh lệch} = \text{Số dư đích} - \text{Số dư nguồn}
\]

| Đối tác | Số dư nguồn kỳ vọng | Số dư R1 | Chênh lệch đích trừ nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | **-30** |
| BP-B | 50 | 80 | **+30** |
| **Tổng** | **130** | **130** | **0** |

Chênh lệch tổng bằng 0 nhưng chênh lệch theo đối tác không bằng 0. Đây là dấu hiệu quan trọng: đối soát chỉ ở cấp tài khoản tổng hợp che mất lỗi phân bổ.

### 3.4. Hạn thanh toán cũng bị gán sai

AR-01 thuộc khách A-09, số tiền 80 triệu, hạn 25/09/2026 nên đã quá hạn tại cutoff 30/09/2026. AR-02 thuộc khách B-09, số tiền 50 triệu, hạn 12/10/2026 nên chưa đến hạn tại cutoff. Khi hai khoản bị hoán đổi, trạng thái quá hạn cũng bị gán sang sai khách hàng. Hệ quả có thể là:

- Gửi nhắc nợ sai đối tác.
- Đánh giá sai tuổi nợ và rủi ro tín dụng.
- Tạm dừng đơn hàng hoặc giảm hạn mức của khách hàng không có khoản quá hạn.
- Không thu hồi đúng khoản đã đến hạn.
- Báo cáo collection và dự báo dòng tiền sai theo khách hàng.

Vì vậy, đối soát phải kiểm tra ít nhất khóa đối tác, số tiền, chứng từ và hạn thanh toán trên từng open item.

## 4. Nguyên tắc đối soát nhiều chiều

### 4.1. Đối soát theo cấp độ

| Cấp kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| Batch | Có đủ số bản ghi và tổng giá trị không? | Count, total amount |
| Tài khoản | Số dư theo GL account có khớp không? | AR control account |
| Đối tác | Số dư có thuộc đúng customer/vendor không? | BP-A, BP-B, BP-C |
| Chứng từ | Có đúng invoice/open item/source ID không? | AR-01, AR-02 |
| Thuộc tính nghiệp vụ | Hạn thanh toán, currency, status, legal entity có đúng không? | AR-01 quá hạn, AR-02 chưa đến hạn |
| Chi tiết định lượng | Số lượng, UoM, đơn giá, lot/serial có đúng không? | 100 chiếc × 600.000 |
| Tài sản | Nguyên giá, hao mòn và giá trị còn lại có đúng không? | 120 - 30 = 90 |
| Ngân hàng | Số dư có khớp sao kê đã xác nhận không? | BK-01 = 40 |

Một lô chỉ được xem là đạt khi các chiều trọng yếu đều khớp. Đạt count/total là điều kiện cần, không phải điều kiện đủ.

### 4.2. Đối chiếu theo khóa nghiệp vụ, không chỉ tên

Khóa đối chiếu nên giữ đủ namespace và phạm vi, ví dụ:

**Source system + source object type + source ID + legal entity/tenant.**

Với chứng từ phải thu, có thể cần thêm customer source ID, document number, fiscal year, currency và due date. Không chỉ ghép theo tên khách hàng, ba ký tự cuối hoặc mã đã loại bỏ tiền tố.

### 4.3. Bảo toàn thuộc tính ngoài số tiền

Các trường có thể không làm thay đổi tổng tiền nhưng ảnh hưởng quyết định nghiệp vụ:

- Customer/vendor và pháp nhân.
- Due date, payment terms, aging status.
- Currency và exchange rate.
- GL/subledger account.
- PO/SO/invoice/contract reference.
- Quantity, UoM, warehouse, lot/serial.
- Asset ID, original cost và accumulated depreciation.
- Bank account và reconciliation status.

Các trường này phải được đưa vào tiêu chí so sánh và báo cáo ngoại lệ.

### 4.4. Quy tắc không chấp nhận sai lệch

Trong bài diễn tập CD-09, không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào. Không áp dụng ngưỡng dung sai để bỏ qua lỗi hoán đổi đối tác. Nếu một sai lệch được chấp nhận trong dự án thực tế, phải có quy tắc, mức trọng yếu, lý do và người phê duyệt; không tự coi là đạt vì tổng sổ cái cân.

## 5. Phát hiện và khoanh vùng lỗi ở lượt R1

### 5.1. Các dấu hiệu cần kiểm tra

Ở R1, các kiểm tra batch ban đầu có thể đều đạt:

- Có đủ hai khoản AR-01 và AR-02.
- Tổng phải thu vẫn là 130 triệu VND.
- Tổng Nợ/Có của bảng cân đối thử vẫn là 350 triệu VND mỗi bên.
- Không có lỗi nạp dữ liệu về mặt kỹ thuật.

Tuy nhiên, khi drill-down theo đối tác, BP-A thiếu 30 triệu và BP-B thừa 30 triệu. Khi đối chiếu từng source ID, AR-01 xuất hiện dưới BP-B thay vì BP-A, AR-02 xuất hiện dưới BP-A thay vì BP-B. Đây là bằng chứng đủ để đánh dấu R1 không đạt.

### 5.2. Quy trình điều tra

1. Chụp lại báo cáo R1 và khóa log trước khi sửa.
2. Lấy source extract nguyên bản có AR-01, AR-02 và partner source ID.
3. Kiểm tra kết quả chuẩn hóa trước và sau bước bỏ tiền tố.
4. Kiểm tra crosswalk được sử dụng ở R1, gồm version, người sửa và thời điểm.
5. Đối chiếu từng source ID với target partner và chứng từ.
6. Xác định phạm vi ảnh hưởng ngoài hai khoản AR: các đối tượng có thể dùng cùng quy tắc chuẩn hóa.
7. Ghi nhận nguyên nhân gốc, dữ liệu sai, báo cáo bị ảnh hưởng và biện pháp ngăn tái diễn.

Không sửa trực tiếp báo cáo R1 để làm cho nó trông đúng. R1 là bằng chứng của lần chạy lỗi; phải giữ nguyên để có thể giải thích vì sao phát hiện, sửa và chạy lại.

### 5.3. Nguyên nhân gốc

Lỗi không nằm ở phép cộng mà ở thiết kế khóa:

- Tiền tố A- và B- có ý nghĩa phân biệt khách hàng.
- Bước chuẩn hóa đã loại bỏ phần tiền tố.
- Hai khóa khác nhau trở thành cùng một giá trị 09.
- Quy trình mapping thủ công ghép nhầm hai source IDs với hai target partners.
- Kiểm soát chỉ nhìn count và total nên không phát hiện hoán đổi.

Biện pháp phòng ngừa phải sửa cả quy tắc khóa và kiểm tra chất lượng, không chỉ đổi lại hai dòng bằng tay.

## 6. Thiết kế khóa và crosswalk an toàn

### 6.1. Không bỏ thành phần định danh có ý nghĩa

Với CD-09, không được biến A-09 và B-09 thành cùng khóa 09. Khóa nguồn phải giữ nguyên source ID, hoặc giữ cấu trúc có namespace và thành phần phân biệt:

| Source ID nguyên bản | Khóa chuẩn an toàn | Target ID |
|---|---|---|
| A-09 | CT09/CUSTOMER/A-09 | BP-A |
| B-09 | CT09/CUSTOMER/B-09 | BP-B |

Ví dụ khóa chuẩn chỉ minh họa cách đưa namespace và object type vào khóa. Không tự ý thay source ID gốc; lưu cả giá trị nguyên bản và giá trị chuẩn hóa.

### 6.2. Phân biệt normalize và identify

Normalize dùng để chuẩn hóa cách biểu diễn, ví dụ bỏ khoảng trắng đầu/cuối hoặc chuẩn hóa chữ hoa/thường khi quy tắc cho phép. Identify dùng để xác định một thực thể duy nhất. Không được dùng thao tác normalize làm mất thành phần phân biệt của business key.

Các bước nên là:

1. Giữ raw source ID bất biến.
2. Xác định namespace, source object type, tenant và legal entity.
3. Áp dụng normalize chỉ trên thành phần được cho phép.
4. Kiểm tra collision: hai source keys khác nhau có trở thành cùng normalized key không?
5. Nếu có collision, chặn auto-match và đưa vào exception queue.
6. Owner xác nhận mapping và bằng chứng trước khi activate.

### 6.3. Kiểm tra collision trước khi nạp

Trước migration, chạy báo cáo nhóm các source IDs có normalized key giống nhau:

~~~sql
SELECT source_system,
       source_object_type,
       normalized_key,
       COUNT(DISTINCT source_id) AS source_id_count
FROM source_key_profile
GROUP BY source_system, source_object_type, normalized_key
HAVING COUNT(DISTINCT source_id) > 1;
~~~

Truy vấn là ví dụ logic. Trong CD-09, kết quả phải phát hiện A-09 và B-09 cùng rơi vào normalized key 09. Các collision chưa được giải quyết không được đi tiếp vào bước tự động gán target.

### 6.4. Crosswalk phải được duyệt và version hóa

Crosswalk tối thiểu cần giữ:

- Source system/object type/source ID nguyên bản.
- Target system/object type/target ID.
- Legal entity/tenant hoặc namespace nếu cần.
- Mapping status và mapping version.
- Rule/condition và ngày hiệu lực.
- Người tạo, người kiểm tra, người duyệt.
- Lý do, evidence và source batch ID.

Sửa mapping cho R2 phải tạo phiên bản/bản ghi có thể truy vết. Không ghi đè lịch sử R1 hoặc xóa log đã tạo.

## 7. Sửa R1 và chuẩn bị lượt chạy R2

### 7.1. Bảo toàn R1

Theo dữ kiện CD-09:

- Giữ nhật ký R1.
- Đánh dấu hai dòng sai: AR-01 và AR-02.
- Ghi lại khóa sai và khóa đúng.
- Lưu báo cáo chênh lệch theo đối tác trước khi sửa.
- Xác định crosswalk version và quy tắc chuẩn hóa đã dùng.

### 7.2. Sửa mapping

Mapping đúng cần là:

| Source ID | Source partner | Target partner đúng | Số tiền |
|---|---|---|---:|
| AR-01 | A-09 | BP-A | 80 |
| AR-02 | B-09 | BP-B | 50 |

Sau khi sửa, kiểm tra lại:

- A-09 và B-09 vẫn là hai khóa riêng.
- AR-01 chỉ map tới BP-A.
- AR-02 chỉ map tới BP-B.
- Due date 25/09/2026 vẫn thuộc AR-01/BP-A.
- Due date 12/10/2026 vẫn thuộc AR-02/BP-B.
- Tổng tiền và số dòng không thay đổi ngoài dự kiến.
- Các đối tượng khác dùng cùng logic chuẩn hóa không bị ảnh hưởng.

### 7.3. Không nạp chồng hai khoản

Trước khi chạy R2, phải dùng thủ tục đặt lại hoặc đảo hợp lệ trong môi trường thử. Không nạp hai khoản mới lên trạng thái R1 đang còn tồn tại, vì sẽ tạo bốn dòng hoặc làm số dư tăng gấp đôi. Cần xác minh target test environment đã trở về trạng thái chuẩn trước khi chạy lại.

Hai phương án thử có công cụ và nhật ký riêng. Không dùng Migration Cockpit để nạp lại vào hệ thống vừa chuyển đổi. Chỉ chạy phương án tương ứng trên môi trường thử có thể đặt lại và ghi rõ run ID, công cụ, snapshot, crosswalk version và log.

### 7.4. Kiểm tra trước khi bấm chạy

- Snapshot nguồn vẫn là cutoff 20:00 ngày 30/09/2026.
- Crosswalk R2 đã được review/approve.
- Môi trường đích đã reset hoặc đã đảo R1 hợp lệ.
- Không còn bản ghi R1 đang hoạt động làm trùng source IDs.
- Batch ID và run ID R2 mới.
- Tác vụ nền và interface không chạy ngoài kế hoạch.
- Có người thực hiện, người kiểm tra và người quyết định khi phát sinh lỗi.

## 8. Xác minh R2 và thử khả năng tải lại

### 8.1. Kết quả phải đạt

Chạy lại cùng đầu vào ở R2 phải giữ đúng một dòng cho từng khóa nguồn:

| Source ID | Target ID | Số tiền | Due date | Trạng thái tại cutoff |
|---|---|---:|---|---|
| AR-01 | BP-A | 80 | 25/09/2026 | Quá hạn |
| AR-02 | BP-B | 50 | 12/10/2026 | Chưa đến hạn |

Kết quả theo đối tác:

| Đối tác | Nguồn kỳ vọng | R2 | Chênh lệch |
|---|---:|---:|---:|
| BP-A | 80 | 80 | 0 |
| BP-B | 50 | 50 | 0 |
| **Tổng** | **130** | **130** | **0** |

R2 chỉ đạt khi từng dòng và thuộc tính nghiệp vụ khớp, không chỉ tổng chênh lệch bằng 0.

### 8.2. Kiểm tra tải lại có tính lặp an toàn

Trong cùng bộ thử, chạy lại cùng đầu vào R2 phải không tạo thêm một dòng cho mỗi source key. Cần kiểm tra:

- Source ID có unique trong batch/namespace theo quy tắc.
- Có idempotency key hoặc quy tắc nhận diện record đã nạp.
- Retry sau timeout không tạo duplicate.
- Kết quả load ghi được target ID và mapping version đã dùng.
- Nếu dữ liệu thay đổi sau lần đầu, quy trình xử lý update/version được định nghĩa rõ.

Tải lại an toàn không có nghĩa cho phép nạp lặp vô hạn. Phải xác định rõ hành vi khi cùng batch ID, batch mới nhưng cùng source snapshot, hoặc source record đã thay đổi.

### 8.3. Nhánh thử riêng với lỗi thiếu trường bắt buộc

Trong nhánh thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra:

- Đối tượng bị từ chối, không tạo record thiếu dữ liệu.
- Lỗi chỉ rõ trường/đối tượng và batch/run ID.
- Không nạp một phần khiến open item liên kết tới BP không hợp lệ.
- Thứ tự tải lại được kiểm soát: bổ sung dữ liệu chủ hợp lệ trước, sau đó nạp lại khoản phụ thuộc.
- Sau tải lại, chỉ có đúng một record cho khóa nguồn.

Nhánh thử này độc lập với R2 đạt chuẩn; không đưa dữ liệu lỗi vào biên bản số dư đã xác minh.

## 9. Đối soát toàn bộ bộ số CD-09

### 9.1. Phải thu theo đối tác và chứng từ

| Source ID | Partner đích | Amount | Due date | Kiểm tra |
|---|---|---:|---|---|
| AR-01 | BP-A | 80 | 25/09/2026 | Quá hạn tại cutoff |
| AR-02 | BP-B | 50 | 12/10/2026 | Chưa đến hạn tại cutoff |
| **Tổng AR** | | **130** | | Đối chiếu GL control account |

### 9.2. Phải trả

| Source ID | Partner đích | Amount | Trạng thái |
|---|---|---:|---|
| AP-01 | BP-C | 70 | Chưa thanh toán |

Kiểm tra partner BP-C, số tiền 70 triệu, due date/payment terms nếu có trong nguồn, trạng thái unpaid và tài khoản AP. Không tự tạo thêm hạn thanh toán khi dữ kiện nguồn không cung cấp.

### 9.3. Tồn kho

| Source ID | Target location | Quantity | Unit value | Total |
|---|---|---:|---:|---:|
| ST-01 | PL1/K01/M01/L01 | 100 chiếc | 600.000 VND | 60.000.000 VND |

Kiểm tra đồng thời mã đích, plant PL1, kho K01, vị trí M01, lot L01, số lượng 100 chiếc và giá trị 60 triệu. Tổng tiền đúng nhưng sai kho/lot vẫn là lỗi vì có thể ảnh hưởng quyền sở hữu, truy xuất và khả năng xuất hàng.

### 9.4. Tài sản cố định

| Source ID | Target asset | Nguyên giá | Hao mòn lũy kế | Giá trị còn lại |
|---|---|---:|---:|---:|
| FA-01 | TS-01 | 120 | 30 | 90 |

Đối soát ID TS-01, nguyên giá 120, hao mòn 30 và giá trị còn lại 90 triệu. Trong bảng cân đối thử, ghi nguyên giá bên Nợ 120 và hao mòn lũy kế bên Có 30; không cộng thêm 90 vào sổ cái.

### 9.5. Tiền gửi ngân hàng

| Source ID | Target bank account | Amount | Bằng chứng |
|---|---|---:|---|
| BK-01 | NH-01 | 40 | Số dư đã đối chiếu sao kê |

Kiểm tra tài khoản NH-01 và bank reconciliation evidence. Không chỉ đối chiếu số dư 40 triệu; cần bảo đảm tài khoản đích đúng và không có bản ghi tiền gửi trùng.

### 9.6. Đối chiếu trial balance

| Chỉ tiêu | Nguồn | Đích kỳ vọng R2 |
|---|---:|---:|
| Tổng Nợ | 350 | 350 |
| Tổng Có | 350 | 350 |
| Chênh lệch Nợ/Có | 0 | 0 |
| AR control account | 130 | 130 |
| AP control account | 70 | 70 |
| Inventory | 60 | 60 |
| Fixed asset gross cost | 120 | 120 |
| Accumulated depreciation | 30 | 30 |
| Bank | 40 | 40 |

Đây là đối chiếu số tổng. Cần kèm đối soát chi tiết theo partner, document, due date, location, asset ID và bank account để chứng minh đúng đối tượng.

## 10. Đồng hồ diễn tập và quyết định tiếp tục hay quay lui

### 10.1. Lịch diễn tập CD-09

| Giờ Việt Nam | Mốc | Bằng chứng/kết quả |
|---|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện | Snapshot số dư nguồn, xác nhận bản phục hồi |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở | Log từng bước, batch ID, mapping version |
| 21:40–22:10 | Đối chiếu R1 | Phát hiện hai khóa khách hàng bị hoán đổi |
| 22:10 | Ước lượng sửa và chạy R2 | Sửa/chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút |
| 22:45 | Mốc quyết định cuối | Phải quyết định tiếp tục hay hoãn/khôi phục |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ | Go/no-go cuối cùng |

### 10.2. Tính cửa sổ R2

Tại 22:10, ước lượng:

- Sửa và chạy R2: 40 phút, kết thúc dự kiến 22:50.
- Kiểm chứng lại: 20 phút, hoàn tất dự kiến 23:10.
- Hạn mở lại: 00:00 ngày 01/10/2026.

Nếu tiếp tục theo ước lượng ban đầu, R2 chỉ được xác nhận lúc 23:10, còn 50 phút đến hạn 00:00.

### 10.3. Tính thời gian quay lui

Quay lui cần:

| Công việc | Thời lượng |
|---|---:|
| Khôi phục | 45 phút |
| Xác minh | 15 phút |
| Dự phòng | 15 phút |
| **Tổng** | **75 phút** |

Mốc quyết định cuối là **22:45**. Nếu đợi đến 23:10 mới biết R2 có đạt hay không, chỉ còn 50 phút, ít hơn 75 phút cần cho khôi phục, xác minh và dự phòng. Vì vậy, không được chờ đến 23:10 mới quyết định quay lui.

### 10.4. Quyết định cho lượt diễn tập có R1 sai

Tại 22:45:

- R1 chưa được chủ nghiệp vụ ký vì hai khoản AR gán sai đối tác.
- R2 chưa hoàn tất kiểm chứng; thời gian dự kiến kết thúc là 23:10.
- Cửa sổ còn lại không đủ cho R2 rồi vẫn giữ đủ thời gian khôi phục.
- Trưởng vận hành xác nhận không còn đủ cửa sổ dự phòng.

Ban chỉ đạo quyết định **hoãn và bắt đầu khôi phục trước hoặc tại 22:45**. Không tiếp tục chờ R2 đến 23:10. Nếu bắt đầu đúng 22:45, lịch dự kiến là khôi phục đến 23:30, xác minh đến 23:45 và giữ 15 phút dự phòng đến 00:00.

Quyết định này dựa trên dữ liệu chưa được xác minh và giới hạn thời gian phục hồi. Không được dùng việc tổng tiền cân ở R1 làm lý do cho phép mở hệ thống.

### 10.5. Lần diễn tập độc lập tiếp theo

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và thử giao dịch hoàn tất trước **22:35**. Trước khi phê duyệt, phải xác nhận đủ:

- Số dư và đối soát chi tiết.
- Phân quyền.
- Kết nối và tác vụ nền.
- Khả năng phục hồi.
- Nhân sự trực và đầu mối xử lý.

Nếu quyết định trước hoặc tại 22:45, vẫn giữ được 75 phút đến hạn 00:00 cho khôi phục, xác minh và dự phòng. Kết quả R2 tốt là điều kiện cần; các điều kiện vận hành khác vẫn phải đạt.

## 11. Xử lý giao dịch ngoại tuyến OFF-09

### 11.1. Phân biệt thời điểm giao dịch và cutoff snapshot

Đơn ngoại tuyến OFF-09 phát sinh lúc **21:55**, sau thời điểm chốt nguồn 20:00 ngày 30/09/2026. Vì vậy:

- Không cộng OFF-09 vào ảnh chốt số dư 20:00.
- Không sửa snapshot nguồn đã khóa để đưa giao dịch phát sinh sau cutoff vào.
- Ghi OFF-09 trong danh sách giao dịch ngoại tuyến/delta riêng.
- Chỉ nhập OFF-09 đúng một lần trên hệ thống được chọn sau khi mở giao dịch.

### 11.2. Kiểm soát nhập đúng một lần

Trước khi nhập:

1. Xác định hệ thống được chọn làm nơi ghi nhận giao dịch sau mở lại.
2. Kiểm tra OFF-09 chưa được nhập vào ERP mới hoặc hệ thống còn lại.
3. Ghi mã đơn, thời điểm phát sinh, người ghi nhận và bằng chứng ngoại tuyến.
4. Nhập một lần sau khi hệ thống mở, theo đúng quy trình nghiệp vụ.
5. Đối chiếu kết quả và đánh dấu OFF-09 đã xử lý.
6. Kiểm tra tác vụ nền/interface không gửi lại đơn gây duplicate.

Nếu giao dịch đã được nhập trong hệ thống được chọn, không nhập lại chỉ vì người dùng gửi thêm một bản giấy hoặc file. Nếu chưa rõ hệ thống nào đã ghi nhận, phải kiểm tra log và trạng thái trước khi thao tác.

### 11.3. Báo cáo sau mở hệ thống

OFF-09 được theo dõi riêng khỏi biên bản số dư cutoff. Báo cáo sau mở cần chỉ ra:

- Giao dịch phát sinh trong freeze window.
- Hệ thống được chọn để nhập.
- Thời điểm nhập và người thực hiện.
- ID chứng từ ERP sau khi nhập.
- Kết quả kiểm tra duplicate.
- Trạng thái interface/job và đối soát sau mở.

## 12. Phân biệt ba loại bằng chứng khi bàn giao

Không dùng một file log để thay thế mọi loại xác nhận. CD-09 yêu cầu phân biệt:

| Loại bằng chứng | Nội dung | Chủ thể |
|---|---|---|
| Nhật ký kỹ thuật | Run ID, thời điểm, bước chạy, lỗi, mapping version, người thực hiện và kết quả load | Đội migration/IT |
| Biên bản đối soát nghiệp vụ | Đối chiếu công nợ, sổ cái, số lượng và giá trị tồn, tài sản, ngân hàng | Finance, Kho và owner nghiệp vụ |
| Quyết định dự án | Tiếp tục, hoãn, quay lui hoặc phê duyệt mở hệ thống | Ban chỉ đạo |

### 12.1. Vai trò ký xác nhận

- **Trưởng tài chính:** ký đối chiếu công nợ và sổ cái.
- **Trưởng kho:** ký số lượng và giá trị tồn.
- **Trưởng vận hành:** xác nhận thời gian cùng khả năng phục hồi.
- **Ban chỉ đạo:** ký quyết định cuối.

Người thực hiện load không tự thay thế người kiểm tra độc lập hoặc người có thẩm quyền quyết định.

### 12.2. Hồ sơ phải lưu

- Mã lượt chạy, môi trường, công cụ và thời điểm.
- Snapshot nguồn, batch ID và cutoff.
- Khóa sai, khóa đúng và mapping version.
- Báo cáo chênh lệch trước và sau.
- Log thực hiện, người chạy và người kiểm tra.
- Bằng chứng khôi phục hoặc reset R1 trước R2.
- Kết quả kiểm tra R2 và nhánh thử trường bắt buộc.
- Biên bản ký của Finance, Kho, Vận hành và Ban chỉ đạo.
- Quyết định hoãn/quay lui hoặc go-live.
- Danh sách theo dõi OFF-09, tác vụ nền, interface và số dư sau mở.

## 13. Theo dõi sau khi mở lại hệ thống

Trong giai đoạn hypercare, cần kiểm tra:

- AR-01 còn ở BP-A, số dư 80 triệu tại snapshot cutoff và hạn 25/09/2026.
- AR-02 còn ở BP-B, số dư 50 triệu tại snapshot cutoff và hạn 12/10/2026.
- AP-01 ở BP-C với số dư chưa thanh toán 70 triệu.
- ST-01 ở PL1/K01/M01/L01 với 100 chiếc và giá trị 60 triệu.
- FA-01 ở TS-01 với nguyên giá 120, hao mòn 30, giá trị còn lại 90 triệu.
- BK-01 ở NH-01 với số dư đã đối chiếu 40 triệu tại cutoff.
- OFF-09 được nhập đúng một lần sau khi mở giao dịch.
- Tác vụ nền, interface, queue và lịch đồng bộ không tạo bản ghi trùng.
- Số dư sau mở được đối chiếu với các giao dịch mới phát sinh sau cutoff.

Khi đối chiếu số dư sau mở, phải tách số dư snapshot cutoff khỏi các giao dịch mới sau cutoff. Ví dụ thu 20 triệu trong bản sao sau R2 không được làm thay đổi biên bản số dư tại 20:00 ngày 30/09/2026.

## 14. Kiểm thử SIT/UAT và tiêu chí nghiệm thu

### 14.1. Ma trận kiểm thử

| Test ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| REC-01 | Đối chiếu count và total của AR | Có 2 dòng, tổng 130 triệu |
| REC-02 | Đối chiếu AR theo BP-A/BP-B | BP-A = 80, BP-B = 50 |
| REC-03 | Chuẩn hóa A-09 và B-09 | Không tạo cùng normalized key không phân biệt |
| REC-04 | Kiểm tra due date của AR-01/AR-02 | AR-01 quá hạn; AR-02 chưa đến hạn tại cutoff |
| REC-05 | Chạy lại cùng đầu vào sau reset | Một dòng cho mỗi source key, không nạp chồng |
| REC-06 | Crosswalk thiếu hoặc sai target | Dòng bị chặn/đưa exception, không gán tùy tiện |
| REC-07 | Thiếu trường bắt buộc của BP-B trong nhánh riêng | BP-B bị từ chối; thứ tự tải lại đúng |
| REC-08 | Đối chiếu AP-01 | BP-C, 70 triệu, unpaid |
| REC-09 | Đối chiếu ST-01 | Đúng location, 100 chiếc × 600.000 = 60 triệu |
| REC-10 | Đối chiếu FA-01 | Nguyên giá 120, hao mòn 30, NBV 90; không ghi thêm 90 vào GL |
| REC-11 | Đối chiếu BK-01 | NH-01 = 40, có sao kê đã đối chiếu |
| REC-12 | Trial balance | Tổng Nợ = Tổng Có = 350 triệu |
| REC-13 | Nạp open item và số dư tổng | Không double count tài khoản đối chiếu |
| REC-14 | R1 sai đối tác nhưng count/total cân | Đối soát theo partner phát hiện -30/+30 |
| REC-15 | Kiểm tra cửa sổ rollback | Quyết định không muộn hơn 22:45 theo lịch diễn tập |
| REC-16 | OFF-09 phát sinh 21:55 | Không vào snapshot 20:00, nhập đúng một lần sau mở |

### 14.2. Tiêu chí nghiệm thu

1. Count và total khớp nguồn, đồng thời từng source ID map đúng target ID.
2. AR đối chiếu đúng BP-A/BP-B theo số tiền và due date.
3. Không có collision khóa sau normalize chưa được xử lý.
4. AP, inventory, fixed asset và bank đúng đối tượng, số tiền/số lượng và thuộc tính.
5. Trial balance Nợ/Có đều 350 triệu; không cộng thêm NBV 90 triệu vào GL.
6. Không có duplicate sau reset/rerun; mỗi source key có đúng một kết quả.
7. Nhánh thử thiếu trường bắt buộc bị từ chối và tải lại theo thứ tự phụ thuộc.
8. Không có sai lệch khóa, số lượng hoặc tiền trên open items trong bài thử.
9. R1 được giữ làm bằng chứng; R2 có run ID và log riêng.
10. Quyết định vận hành giữ đủ thời gian quay lui 75 phút theo mốc diễn tập.
11. OFF-09 được theo dõi ngoài snapshot cutoff và nhập đúng một lần.
12. Finance, Kho, Vận hành và Ban chỉ đạo ký đúng phần trách nhiệm.

## 15. Thử giao dịch sau R2 trong bản sao riêng

### 15.1. Mục tiêu

Sau khi R2 đã đúng mapping, dùng một bản sao sau R2 để kiểm tra giao dịch thu tiền cho AR-01. Đây là giao dịch thử sau snapshot, không thuộc số dư cutoff 20:00 ngày 30/09/2026.

### 15.2. Dữ kiện và kết quả

Thu thử **20 triệu VND** cho AR-01:

| Đối tác | Số dư sau R2 | Thu thử | Số dư còn lại |
|---|---:|---:|---:|
| BP-A (AR-01) | 80 | 20 | **60** |
| BP-B (AR-02) | 50 | 0 | **50** |
| **Tổng AR** | **130** | **20** | **110** |

Tiền gửi tăng từ 40 lên **60 triệu VND** sau giao dịch thu thử. Bản sao sau R2 phải thể hiện AR-01 giảm từ 80 xuống 60 tại BP-A, AR-02 vẫn là 50 tại BP-B, và bank balance tăng từ 40 lên 60.

### 15.3. Kiểm soát thử nghiệm

- Giao dịch thu 20 triệu phải gắn đúng AR-01/BP-A.
- Không phân bổ tiền thu vào AR-02/BP-B.
- Giữ receipt ID, bank reference và thời điểm thử.
- Đối chiếu AR subledger với GL và bank trong bản sao.
- Đánh dấu đây là giao dịch thử sau R2.
- Không cộng giao dịch này vào biên bản số dư tại cutoff.

Nếu biên bản cutoff bị thay đổi thành AR 110 và bank 60, đó là sai phạm vi thời gian: số liệu đã trộn snapshot ban đầu với giao dịch thử sau snapshot.

## 16. Bài tập tự thực hành CD-09

**Tình huống:** CT09 dùng VND, giờ Việt Nam, cutoff 20:00 ngày 30/09/2026. Môi trường đích là môi trường thử có thể đặt lại. Các số tiền trong bài tính bằng triệu đồng.

Nguồn có AR-01 80 triệu của A-09, hạn 25/09; AR-02 50 triệu của B-09, hạn 12/10; AP-01 70 triệu của BP-C chưa thanh toán; ST-01 có 100 chiếc tại PL1/K01/M01/L01, đơn giá 600.000 đồng; FA-01 có nguyên giá 120, hao mòn lũy kế 30 và giá trị còn lại 90; BK-01 có 40 triệu đã đối chiếu sao kê.

Bảng cân đối thử nguồn có Nợ: phải thu 130, tồn kho 60, nguyên giá 120, tiền 40; Có: hao mòn lũy kế 30, phải trả 70, vốn 250. Tổng Nợ và Có mỗi bên 350. Giá trị còn lại 90 của FA-01 không được ghi thêm vào GL.

Ở R1, bước chuẩn hóa làm A-09 và B-09 cùng thành 09, sau đó hai khoản AR bị hoán đổi: AR-01 sang BP-B, AR-02 sang BP-A. Count vẫn là hai và tổng AR vẫn 130. Chênh lệch theo quy ước đích trừ nguồn là BP-A âm 30, BP-B dương 30.

Lịch diễn tập: khóa giao dịch và snapshot 20:00–20:30; chuẩn hóa/nạp 20:30–21:40; phát hiện R1 21:40–22:10. Sửa và chạy R2 40 phút, kiểm chứng 20 phút. R2 theo ước lượng hoàn tất 23:10. Hạn mở lại 00:00; quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng; mốc quyết định cuối 22:45. Đơn ngoại tuyến OFF-09 phát sinh 21:55, phải nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch và không cộng vào snapshot 20:00.

**Yêu cầu:**

1. Lập bảng đối chiếu AR theo source ID, partner đúng, partner R1, số tiền và due date.
2. Tính chênh lệch BP-A/BP-B theo quy ước target minus source và giải thích vì sao tổng AR vẫn cân.
3. Nêu các kiểm tra ngoài count/total để phát hiện sai đối tác và sai tuổi nợ.
4. Đề xuất khóa chuẩn/crosswalk an toàn để A-09 và B-09 không bị trùng.
5. Nêu cách bảo toàn R1, reset/đảo hợp lệ, chạy R2 và kiểm tra tải lại mà không nạp chồng.
6. Tính thời điểm hoàn tất R2 và xác định vì sao phải quyết định hoãn/quay lui trước hoặc tại 22:45.
7. Nêu cách kiểm tra nhánh thử thiếu trường bắt buộc của BP-B.
8. Xác định dữ liệu nào được đưa vào snapshot cutoff, cách nhập OFF-09 và cách loại giao dịch thử thu 20 triệu khỏi biên bản chốt.
9. Nêu các vai trò phải ký và bằng chứng cần bàn giao.

### 16.1. Gợi ý tự đối chiếu

- Mapping đúng: AR-01 → BP-A, 80 triệu, hạn 25/09/2026; AR-02 → BP-B, 50 triệu, hạn 12/10/2026.
- R1: BP-A nhận 50 thay vì 80 nên chênh lệch -30; BP-B nhận 80 thay vì 50 nên chênh lệch +30. Tổng chênh lệch bằng 0 vì hai khoản bị hoán đổi, nhưng đối tác và due date sai.
- R2 phải có đúng một dòng cho mỗi source ID, đúng target partner, amount, due date và mapping version. Đối soát thêm account, source document, legal entity, aging, quantity, location, asset và bank.
- Không bỏ tiền tố A-/B- nếu nó là thành phần phân biệt. Giữ raw source ID, namespace/object type/legal entity và collision check trước auto-match.
- Giữ nguyên log R1, đánh dấu hai dòng sai, sửa crosswalk có version/evidence, reset hoặc đảo hợp lệ môi trường thử rồi mới chạy R2. Không nạp chồng hai khoản mới và không dùng Migration Cockpit để nạp lại vào hệ thống vừa chuyển đổi.
- R2: 22:10 + 40 phút + 20 phút = **23:10**. Từ 23:10 đến 00:00 còn 50 phút, trong khi quay lui cần 75 phút. Vì vậy, phải quyết định trước hoặc tại **22:45**, hoãn và bắt đầu khôi phục; không chờ R2 xong lúc 23:10.
- Nhánh thử riêng phải từ chối BP-B khi thiếu trường bắt buộc, ghi lỗi, không nạp open item phụ thuộc vào partner không hợp lệ; sau khi bổ sung dữ liệu chủ, tải lại theo đúng thứ tự và kiểm tra không duplicate.
- OFF-09 phát sinh 21:55 nằm ngoài cutoff 20:00. Theo dõi trong danh sách ngoại tuyến/delta, chọn một hệ thống ghi nhận sau mở và nhập đúng một lần. Thu thử 20 triệu cho AR-01 chỉ chạy trong bản sao sau R2: BP-A còn 60, BP-B còn 50, bank tăng từ 40 lên 60; loại giao dịch thử khỏi biên bản cutoff.
- Trưởng tài chính ký công nợ và GL; trưởng kho ký lượng và giá trị; trưởng vận hành xác nhận thời gian và khả năng phục hồi; Ban chỉ đạo ký quyết định cuối. Lưu run ID, timestamp, khóa sai/đúng, báo cáo variance trước/sau, người thực hiện/kiểm tra và quyết định.

## 17. Checklist nghiệm thu đối soát lô migration

### Khóa và mapping

- [ ] Source ID nguyên bản được giữ, không mất namespace hoặc tiền tố có ý nghĩa.
- [ ] Có kiểm tra collision sau normalize.
- [ ] Crosswalk có source system/object type, target ID, version, trạng thái và evidence.
- [ ] AR-01 map đúng BP-A; AR-02 map đúng BP-B.
- [ ] Due date và trạng thái aging đi theo đúng source document/partner.
- [ ] Không có mapping ambiguous hoặc sai target chưa được giải quyết.

### Số dư và thuộc tính

- [ ] Count và total khớp nguồn.
- [ ] AR đối chiếu theo partner và document, không chỉ theo tài khoản tổng.
- [ ] AP-01 đúng BP-C và 70 triệu chưa thanh toán.
- [ ] ST-01 đúng PL1/K01/M01/L01, 100 chiếc và 60 triệu.
- [ ] FA-01 đúng TS-01, nguyên giá 120, hao mòn 30, giá trị còn lại 90.
- [ ] BK-01 đúng NH-01 và 40 triệu đã đối chiếu.
- [ ] Trial balance Nợ/Có đều 350 triệu; không nạp thêm NBV 90 triệu vào GL.
- [ ] Không double count giữa opening balance và open item/subledger load.

### R1, R2 và quyết định vận hành

- [ ] R1 được bảo toàn làm bằng chứng và đánh dấu đúng hai dòng sai.
- [ ] R1 được reset/đảo hợp lệ trước R2; không nạp chồng.
- [ ] R2 có run ID/log riêng và đúng một dòng cho mỗi source key.
- [ ] Nhánh thiếu trường bắt buộc của BP-B bị từ chối và tải lại theo thứ tự.
- [ ] Có đối soát lại sau R2 và xác nhận không còn sai khóa/số lượng/tiền.
- [ ] Quyết định hoãn/quay lui không muộn hơn 22:45 khi R2 dự kiến xong 23:10.
- [ ] Có đủ 75 phút cho khôi phục, xác minh và dự phòng.
- [ ] Lần diễn tập tiếp theo có R2 và thử giao dịch xong trước 22:35; các điều kiện go/no-go khác cũng đạt.

### Giao dịch sau cutoff và bàn giao

- [ ] OFF-09 không nằm trong snapshot 20:00 và được nhập đúng một lần sau mở.
- [ ] Thử thu 20 triệu chỉ ở bản sao sau R2; không đưa vào biên bản cutoff.
- [ ] Nhật ký kỹ thuật, biên bản nghiệp vụ và quyết định dự án được lưu riêng.
- [ ] Finance, Kho, Vận hành và Ban chỉ đạo ký đúng trách nhiệm.
- [ ] Sau mở có theo dõi OFF-09, tác vụ nền, interface, queue và số dư.

**Kết quả cần đạt** là lô migration được chứng minh đúng ở cấp bản ghi, đối tác, chứng từ, hạn thanh toán, số lượng, giá trị và tài khoản. Một lô có tổng tiền cân nhưng gán sai khách hàng vẫn phải bị từ chối. R1 phải được giữ làm bằng chứng; R2 chỉ được chấp nhận sau khi mapping đúng, không nạp trùng và được kiểm chứng trong cửa sổ vận hành đủ an toàn.
