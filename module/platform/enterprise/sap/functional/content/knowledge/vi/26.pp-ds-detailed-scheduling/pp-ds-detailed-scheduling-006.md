# Chọn chiến lược lập lịch và đánh giá thứ tự lệnh do heuristic đề xuất

## 1. Mục tiêu và vị trí của bài học

Trong **SAP PP/DS (Production Planning and Detailed Scheduling)**, một đề xuất lập lịch tốt phải trả lời đồng thời hai câu hỏi: **lệnh nào chạy trước** và **lệnh đó có thể chạy lúc nào trên năng lực thực tế**. Một thứ tự có vẻ hợp lý theo ngày hạn có thể thất bại vì lịch dừng máy, thời gian đổi sản phẩm, công đoạn không được ngắt quãng hoặc lệnh đã cố định; ngược lại, một lịch khả thi về công suất vẫn có thể giao hàng muộn.

Bài thuộc chương **Lập lịch chi tiết SAP PP/DS**, với chủ đề **chọn chiến lược lập lịch và đánh giá thứ tự lệnh do heuristic đề xuất**. Theo vai trò **SAP_FUNCTIONAL**, người học cần cấu hình và kiểm chứng quan hệ giữa nhu cầu/đơn sản xuất, dữ liệu chủ sản xuất, năng lực thiết bị, lịch bảo trì, kế hoạch cung ứng, xác nhận hoạt động và kết quả nghiệp vụ sau khi lập lịch. Đích đến không chỉ là biểu đồ Gantt đẹp mà là **lịch có thể giải thích, có bằng chứng về hạn giao, không vi phạm tài nguyên và không tự ý làm sai chứng từ gốc**.

Sau bài này, người học có thể:

1. Phân biệt **heuristic**, **quy tắc sắp xếp ưu tiên**, **detailed scheduling strategy** và **optimization**.
2. Xác định dữ liệu đầu vào của bài toán: resource, ca làm việc, downtime, setup time, processing time, due date, material availability, trạng thái cố định.
3. Chọn quy tắc sắp thứ tự theo mục tiêu, sau đó **kiểm tra lập lịch hữu hạn (finite scheduling)** thay vì mặc định đề xuất đầu tiên là tối ưu.
4. Tính và so sánh các chỉ số **trễ hạn, quá tải, thời gian đổi mẫu, thời gian trống, tỷ lệ sử dụng năng lực**.
5. Đọc và xử lý các kết quả từ tình huống nhà máy `nha-may` / `NM-06` đúng giờ Việt Nam, không gộp chi phí hoặc số lượng của các nhánh khác.
6. Thiết kế kiểm thử UAT, xử lý ngoại lệ và ghi bằng chứng phê duyệt lịch cuối.

> **Phạm vi sản phẩm:** tên heuristic/strategy profile, chức năng Detailed Scheduling Planning Board, Product View, resource planning và cách liên kết PP/DS–PP/PM thay đổi theo phiên bản SAP ECC/APO, SAP S/4HANA embedded PP/DS, loại triển khai và phạm vi cấp phép. Các thao tác bên dưới diễn tả **nguyên tắc chức năng**, không giả định mọi hệ thống có sẵn một heuristic cùng tên hoặc tự triển khai mọi ràng buộc nếu chưa cấu hình.

## 2. Hiểu đúng “thứ tự lệnh” và “lịch có năng lực”

### 2.1. Bốn khái niệm dễ bị nhầm

| Khái niệm | Trả lời câu hỏi | Không tự bảo đảm |
| --- | --- | --- |
| **Quy tắc ưu tiên/dispatching rule** | Lệnh A hay B được xem trước? | Thứ tự đó có khả thi khi tính lịch máy, bảo trì và setup hay không |
| **Heuristic** | Áp dụng một quy tắc/thuật toán theo cấu hình để tạo hoặc sửa đề xuất sản xuất, thứ tự hoặc thời điểm | Tìm được phương án tối ưu toàn cục hoặc đáp ứng mọi KPI |
| **Detailed scheduling strategy** | Khi xếp một hoạt động, tìm khe hữu hạn ra sao; cho phép đẩy/chèn, lập xuôi/ngược, xử lý quan hệ và cố định thế nào? | Dữ liệu lịch, setup và trạng thái thực tế đã hoàn toàn chính xác |
| **Optimizer** | Tìm phương án tốt theo mô hình mục tiêu/ràng buộc được khai báo | Có nghiệm đúng mọi mục tiêu nếu ràng buộc xung đột hoặc dữ liệu đầu vào thiếu |

Một heuristic có thể xếp A trước B theo **earliest due date (EDD)**, nhưng nếu calendar bỏ qua downtime thì lịch kết quả vẫn không thể thực thi. Tương tự, cách xếp theo **shortest processing time (SPT)** có thể làm B chạy trước A, tạo ít thời gian chờ trung bình trong một số bối cảnh nhưng làm A trễ hạn nghiêm trọng.

**Đề xuất heuristic là một giả thuyết kế hoạch cần kiểm chứng.** Thứ tự lệnh là một đầu ra; lịch thời gian thực tế còn phụ thuộc lựa chọn resource, available capacity, setup transitions, pegging/quan hệ tiền nhiệm, material readiness và các ràng buộc cố định.

### 2.2. Mức độ ràng buộc

- **Hard constraint:** không chồng hai hoạt động trên máy chỉ cho phép một hoạt động; không xếp vào khoảng downtime đã khóa; không chia hoạt động liên tục nếu thiết kế không cho phép; không đổi lệnh đã firmed khi chế độ lập lịch bảo vệ chúng.
- **Soft objective/penalty:** giảm trễ hạn, hạn chế setup, ưu tiên khách hàng quan trọng, giảm WIP hoặc đổi máy, tối ưu tải.
- **Ràng buộc nghiệp vụ được nâng thành gate:** ví dụ giao A đúng 12:00 là tiêu chí nghiệm thu bắt buộc của ca thử. Trong SAP, due date có thể chỉ sinh cảnh báo trễ, không phải tự động **cấm** mọi lịch trễ. Phải biết yêu cầu duyệt mới phân loại Pass/Fail.

Trong bài tập `nha-may`, **máy không chạy song song**, công đoạn **không được ngắt quãng**, setup **mất một giờ liên tục**, downtime 12:00–13:00 phải được giữ nguyên theo lịch đã duyệt.

## 3. Dữ liệu đầu vào cần khóa trước khi chạy heuristic

### 3.1. Dữ liệu chủ và thông số lập lịch

| Nhóm | Dữ liệu phải xác nhận | Tác động tới thứ tự/lịch |
| --- | --- | --- |
| **Product/production data** | Material, plant, planning relevance, production data structure (PDS)/quy trình hoặc nguồn hợp lệ | Hoạt động cần resource nào, duration và relationship gì |
| **Nguồn lệnh** | Planned order/production order, quantity, start/end/requirement date, priority, trạng thái firmed/fixed | Xác định tập lệnh có thể điều độ và ràng buộc hạn |
| **Resource/work center** | MX-01 và capacity calendar, số đơn vị công suất, thời gian chạy song song, shift | Có thể xếp một hay nhiều hoạt động cùng lúc |
| **Downtime** | Bảo trì 12:00–13:00, calendar exception, thời điểm có hiệu lực | Chặn resource đúng khoảng dừng |
| **Setup** | Setup group/state, setup time hoặc setup matrix, điều kiện phụ thuộc thứ tự | Xác định chuyển A→B cần bao lâu và cần khe liên tục |
| **Thời gian xử lý** | A 4 giờ, B 3 giờ; đơn vị thời gian, calendar và tính không chia nhỏ | Xác định chiều dài khối hoạt động |
| **Material/precedence** | Availability dates, component shortages, predecessor/successor relationships, receipts | Không xếp máy khả thi nhưng vật tư chưa sẵn |
| **Ngày và timezone** | Ngày làm việc, ngày hạn, timezone nguồn và ngày hiển thị | Tránh sai một giờ hoặc sai ngày khi chuyển timestamp |
| **Planning settings** | Planning horizon, strategy profile, finite mode, scheduling direction, alert behavior | Ảnh hưởng đến lịch được heuristic đề xuất |
| **Integration/status** | Status order, production confirmations, PM reservations, optimizer/heuristic last run | Không sắp lại phần đã thực thi hoặc lệnh bị khóa |

**Không suy chỉ từ tên `MX-01` rằng mọi công suất đã được tích hợp đúng.** Cần kiểm tra công suất **work center/resource**, calendar, capacity category, mức tiêu thụ công suất và đối tượng nguồn phù hợp trong thiết kế hệ thống. Với embedded PP/DS, việc chuẩn bị resource, PDS và đối tượng advanced planning phụ thuộc setup thực tế.

### 3.2. Đầu vào không thể thiếu để so sánh hai phương án

1. Cùng **nhà máy**, resource và ca.
2. Cùng **tập lệnh**, duration, đơn vị thời gian và readiness.
3. Cùng downtime/bảo trì và quy tắc setup.
4. Cùng due date, trạng thái firmed, material availability.
5. Cùng ngày/chạy giả lập; chỉ thay **thứ tự** hoặc một tham số chiến lược được công bố.
6. Ghi rõ giả định về **overtime/alternative resource**. Nếu chưa được phê duyệt thì **không** tự thêm vào capacity.

Nếu so “A rồi B” với “B rồi A” mà đồng thời xóa downtime hoặc cho phép ngắt công đoạn, đó không còn là phép so sánh hiệu quả của **thứ tự**.

## 4. Tình huống thực hành `nha-may` — lịch MX-01 ngày 22/06/2026

### 4.1. Dữ liệu gốc cần dùng

Tình huống `NM-06` mô tả **nhà máy NM01, tháng 06/2026, giờ Việt Nam**. Bài này chỉ sử dụng nhánh **lập lịch hữu hạn và bảo trì**, không cộng sản lượng, chất lượng hoặc chi phí của những nhánh độc lập vào phép tính lịch.

| Thuộc tính | Dữ kiện của tình huống |
| --- | --- |
| Nhà máy/tài nguyên | **NM01 / MX-01** |
| Ngày lập lịch | **22/06/2026**, giờ Việt Nam |
| Ca làm việc | **08:00–17:00** |
| Khoảng dừng bảo trì đã duyệt | **12:00–13:00** |
| Năng lực | **Không chạy hai lệnh song song** |
| Lệnh A | Cần **4 giờ liên tục**, hạn hoàn thành **12:00** |
| Lệnh B | Cần **3 giờ liên tục**, hạn hoàn thành **17:00** |
| Setup đổi sản phẩm | **1 giờ liên tục**, phải bố trí trên máy |
| Điều kiện sẵn sàng | Máy sẵn sàng cho cả hai lệnh lúc đầu ca |
| Phân chia công đoạn | **Không được ngắt** mỗi công đoạn để ghép nhiều khoảng nhỏ |
| Mục tiêu | Xếp đủ A và B trong lịch được phép, đúng hạn nếu có phương án |

**Không thêm nguồn lực phụ hoặc ca tăng giờ** trong ca cơ sở. Những thay đổi capacity thuộc **nhánh thử riêng** và cần phê duyệt.

### 4.2. Đề bài cho người học

Trước khi xem phần tự đối chiếu, hãy:

1. Tính **thời gian máy thực sự sẵn sàng** trong ca sau bảo trì.
2. Chọn quy tắc ưu tiên giữa **EDD** (hạn sớm hơn) và **SPT** (thời gian gia công ngắn hơn); dự đoán khác biệt.
3. Lập lịch hữu hạn cho thứ tự **A→B**, vẽ các khoảng hoạt động, setup và downtime.
4. Xem thứ tự **B→A** có đáp ứng hạn 12:00 của A không.
5. Tính **độ trễ** và **khả năng chèn một lệnh gấp 60 phút** khi A đã cố định.
6. Đánh giá điều gì xảy ra nếu khoảng dừng máy kéo dài thêm **30 phút sau 13:00**.

Đây là bài toán **finite capacity** với hai lệnh trên cùng một resource, không phải bài toán cộng thời gian theo thứ tự bất kỳ rồi bỏ qua calendar.

## 5. Tính công suất khả dụng và lịch đạt

### 5.1. Công suất thực dùng được

Tổng thời gian ca là:

`17:00 − 08:00 = 9 giờ`.

Downtime bảo trì:

`13:00 − 12:00 = 1 giờ`.

**Năng lực ròng trong ca:** `9 − 1 = 8 giờ`.

Khối lượng sử dụng resource cần xếp:

`4 giờ (A) + 1 giờ (setup) + 3 giờ (B) = 8 giờ`.

Vì vậy, trong ca cơ sở **tỷ lệ sử dụng năng lực ròng = 8 / 8 × 100% = 100%**, **giờ dự phòng = 0**. Tuy nhiên, tổng giờ bằng nhau **chưa đủ** chứng minh có lịch hợp lệ: hai khoảng khả dụng là **08:00–12:00** và **13:00–17:00**, nên vị trí A, setup và B phải **khớp các khoảng** mà không ngắt các hoạt động.

### 5.2. Tự đối chiếu: thứ tự A→B

| Khoảng giờ | Resource MX-01 | Thời lượng | Ghi chú |
| --- | --- | ---: | --- |
| **08:00–12:00** | **Lệnh A** | **4 giờ** | Hoàn thành đúng hạn 12:00 |
| **12:00–13:00** | **Bảo trì — không sản xuất/setup** | **1 giờ** | Downtime đã duyệt |
| **13:00–14:00** | **Đổi sản phẩm A→B** | **1 giờ** | Setup liên tục |
| **14:00–17:00** | **Lệnh B** | **3 giờ** | Hoàn thành đúng hạn 17:00 |

Biểu diễn trên trục thời gian (mỗi ô là một giờ):

```text
22/06/2026 — MX-01, giờ Việt Nam
Giờ      08  09  10  11  12  13  14  15  16  17
          |---|---|---|---|---|---|---|---|---|
Trạng thái [      A: 4 giờ      ][ PM ][SU ][  B: 3 giờ   ]
Hạn A                          12:00
Hạn B                                                 17:00
```

Kết quả định lượng:

- **A:** kết thúc **12:00**, hạn **12:00** → trễ **0 phút**.
- **B:** kết thúc **17:00**, hạn **17:00** → trễ **0 phút**.
- **Resource overlap:** **0 phút**.
- **Setup:** **1 giờ**, không lấn vào bảo trì.
- **Downtime được giữ:** **12:00–13:00**, không bị heuristic tự xóa.
- **Làm thêm giờ:** **0** trong phương án chuẩn.
- **Tổng thời gian sử dụng công suất khả dụng:** **8/8 giờ**.

Đây là **lịch đạt yêu cầu** của tình huống. Nó không chứng minh một heuristic cụ thể của SAP *chắc chắn* tự tìm ra lịch này; muốn xác nhận phải chạy đúng heuristic/strategy profile của môi trường test và xem các hoạt động được xếp ra sao.

## 6. Chọn chiến lược: EDD, SPT và khả năng lập lịch hữu hạn

### 6.1. Quy tắc EDD: hạn đến trước chạy trước

Với hai lệnh đã sẵn sàng:

- A có **due date/time 12:00**.
- B có **due date/time 17:00**.

**EDD → A trước B**, sau đó lập lịch hữu hạn vào resource MX-01. Kết quả chuẩn là A 08:00–12:00, bảo trì, setup 13:00–14:00, B 14:00–17:00.

EDD thường dễ giải thích khi mục tiêu chính là **bảo vệ hạn giao**. Nhưng EDD chỉ là **thứ tự ưu tiên**; nó không biết có downtime, setup hay vật tư đúng lúc nếu dữ liệu và strategy không đưa những điều kiện đó vào lập lịch.

### 6.2. Quy tắc SPT: lệnh ngắn trước

- B cần **3 giờ**.
- A cần **4 giờ**.

**SPT → B trước A**, dẫn tới rủi ro trễ hạn của A. Nếu setup B→A mất 1 giờ như quy tắc đổi sản phẩm, lịch minh họa **trong trường hợp trạng thái setup có thể được duy trì qua khoảng dừng bảo trì** là:

| Khoảng giờ | Hoạt động |
| --- | --- |
| **08:00–11:00** | B hoàn tất, trước hạn 17:00 |
| **11:00–12:00** | Setup B→A liên tục |
| **12:00–13:00** | Bảo trì |
| **13:00–17:00** | A liên tục, hoàn tất lúc 17:00 |

Lúc này A **trễ 5 giờ** so với hạn 12:00. Nếu mô hình thiết bị **không cho phép duy trì setup qua bảo trì**, lịch B→A có thể còn kém thuận lợi hơn hoặc cần phương án khác; dữ kiện bài gốc không quy định chi tiết điều này. **Kết luận bền vững:** khi B đã chạy 08:00–11:00, A không thể hoàn tất **4 giờ liên tục trước 12:00** trên máy đơn này. Vì vậy **B→A không đạt hạn A**.

### 6.3. Đối chiếu chiến lược

| Tiêu chí | **A→B (EDD)** | **B→A (SPT)** |
| --- | --- | --- |
| Lệnh được ưu tiên | A hạn 12:00 | B thời gian ngắn hơn |
| Khả năng đáp ứng hạn A | **Đạt: 12:00** | **Không đạt** |
| Khả năng đáp ứng hạn B | **Đạt: 17:00** | Có thể đạt, tùy lập lịch setup |
| Tardiness A | **0** | Ít nhất có trễ; lịch minh họa **5 giờ** |
| Downtime 12:00–13:00 | Giữ nguyên | Vẫn phải giữ nguyên |
| Setup liên tục | 13:00–14:00 | Phải tìm khe và xác nhận setup persistence |
| Đánh giá theo mục tiêu “hai lệnh đúng hạn” | **PASS** | **FAIL** |

**Không dùng kết luận “SPT luôn sai”**: SPT có thể hợp lý trong bài toán giảm flow time, giảm WIP hoặc khi hạn giao không khắt khe. Trong **tình huống này**, mục tiêu đúng hạn A và B làm EDD trở thành lựa chọn phù hợp hơn. Với nhiều lệnh và các setup phụ thuộc thứ tự, có thể cần thêm rule, mô phỏng hoặc optimization để tìm phương án tốt.

### 6.4. Các cách ưu tiên khác và câu hỏi cần trả lời

| Tiêu chí | Ưu điểm | Cần cảnh giác |
| --- | --- | --- |
| **EDD – Earliest Due Date** | Dễ giải thích, bảo vệ hạn | Không bảo đảm hạn nếu tải vượt công suất |
| **SPT – Shortest Processing Time** | Có thể giảm thời gian chờ/flow time trung bình | Có thể đẩy lệnh gấp dài hơn trễ hạn |
| **Critical Ratio / Least Slack** | Xét thời gian còn lại tới hạn và thời lượng cần dùng | Phải tính calendar/setup/material đúng để slack đáng tin |
| **Priority class** | Phản ánh mức phục vụ khách hàng/quyết định kinh doanh | Cần phê duyệt priority, không tự vượt qua firming/downtime |
| **Setup-minimizing sequence** | Giảm lần đổi sản phẩm/thời gian setup | Có thể hy sinh hạn giao; cần setup matrix chính xác |
| **Forward/backward scheduling** | Có thể tập trung ngày sẵn sàng hoặc hạn cuối | Backward scheduling chưa chắc tìm lịch hữu hạn nếu thiếu capacity |

Một strategy profile trong PP/DS có thể cho phép các cách scheduling cụ thể; thứ tự lệnh chỉ là một trong các thành phần đầu vào. Cần ghi **mã/phiên bản heuristic, sort criterion, strategy profile, horizon, resource selection và các quy tắc fixed/firmed** khi lưu UAT.

## 7. Heuristic không được che xung đột: thử dừng máy tăng 30 phút

### 7.1. Dữ liệu từ tình huống `nha-may`

Nhánh thử độc lập với lịch chuẩn giả định **máy tiếp tục dừng 30 phút sau 13:00**, tức resource chưa sẵn sàng cho setup đến **13:30**. Duy trì A đã chạy/được xếp 08:00–12:00, B cần 3 giờ liên tục và setup 1 giờ liên tục. Bảo trì gốc 12:00–13:00 vẫn có hiệu lực.

**Lịch sớm nhất của phần sau A:**

| Mốc | Hoạt động |
| --- | --- |
| 08:00–12:00 | A, đúng hạn |
| 12:00–13:30 | Máy dừng: 1 giờ gốc + 30 phút bổ sung |
| 13:30–14:30 | Setup A→B, 1 giờ liên tục |
| 14:30–17:30 | B, 3 giờ liên tục nếu **được phê duyệt tăng ca** |

Tính:

- Công suất trong ca chuẩn sau downtime kéo dài: `9 − 1,5 = 7,5 giờ`.
- Tổng nhu cầu công suất A + setup + B: **8 giờ**.
- **Thiếu 0,5 giờ** so với ca chuẩn.
- **B hoàn tất sớm nhất 17:30** khi có lịch tăng ca hợp lệ; **trễ hạn 30 phút** so với hạn 17:00.
- Khi không có tăng ca, **không có lịch để kết thúc B cùng ca 22/06**, phải chuyển B sang **ca khả dụng tiếp theo** và báo lại ngày giao. Không có dữ liệu giờ mở ca sau trong tình huống, nên **không bịa giờ hoàn thành ca tiếp theo**.

Lịch vẽ ra ngoài 17:00 không được coi là **hợp lệ** chỉ vì hình có thể kéo thanh hoạt động. Nếu vượt shift mà chưa được duyệt overtime, heuristic cần nêu **capacity violation/alert**, hoặc đẩy hoạt động sang khoảng khả dụng tiếp theo theo strategy; tránh chấp nhận lịch ngoài năng lực.

### 7.2. Giới hạn của đề xuất heuristic

Một heuristic tìm vị trí B 14:00–17:00 dựa vào downtime cũ sẽ trở nên **không còn đúng sau khi lịch dừng máy thay đổi**. Quy trình đúng:

1. Cập nhật/đồng bộ lịch downtime tại resource theo thẩm quyền.
2. Ghi version/timestamp của resource calendar dùng cho lần lập lịch.
3. Reschedule **những hoạt động được phép dịch**, bảo vệ operation đã fixed/thực thi.
4. Đọc alerts: trễ hạn, ngoài ca, overlap, setup thiếu giờ.
5. Trình hai phương án nghiệp vụ: **tăng ca đã phê duyệt** hoặc **chuyển B sang ca tiếp theo và thống nhất lại hạn giao**.

Không tự rút processing time B từ 3 giờ còn 2,5 giờ, bỏ setup hay giả định chạy song song để làm hai hạn giao đều đạt. Đó là **thay dữ liệu nghiệp vụ** chứ không phải tối ưu thứ tự.

## 8. Lệnh A đã cố định: có chèn được lệnh gấp 60 phút?

Trong tình huống gốc, **A đã fixed** trong khối **08:00–12:00**. Có yêu cầu chèn **lệnh gấp cần 60 phút** vào khoảng đó. Với resource MX-01 **không chạy song song**, không được ngắt A và không có công suất trống:

- 08:00–12:00: **A chiếm kín 4 giờ**.
- 12:00–13:00: **bảo trì**, không phải thời gian sản xuất.
- 13:00–14:00: **setup A→B**, cần liên tục.
- 14:00–17:00: **B chiếm kín 3 giờ**.

Tổng thời gian máy ròng đã dùng **8/8 giờ**. Vì thế **không thể chèn 60 phút** mà vẫn giữ nguyên A cố định, setup, downtime, B trong ca và các hạn đã duyệt.

**Các lựa chọn cần đánh giá với chủ nghiệp vụ:**

- Xin thêm công suất hoặc một ca/khung giờ hợp lệ; phải kiểm tra resource thực sự có thể chạy hoạt động gấp và những điều kiện chuyển resource.
- Đàm phán lại thời điểm giao của B hoặc của lệnh gấp.
- Thay đổi ưu tiên/điều phối hoạt động **chỉ khi người có thẩm quyền cho phép**, không tự gỡ fixed status của A.
- Chọn nguồn lực thay thế **nếu hệ thống thực có dữ liệu đủ điều kiện**; đề bài không cung cấp một resource thứ hai nên không được coi đây là phương án sẵn có.

**Tiêu chí UAT:** mọi đề xuất đặt lệnh gấp chồng lên A 08:00–12:00 hoặc downtime đều phải **bị từ chối/cảnh báo là xung đột** theo chế độ kiểm soát hữu hạn đã duyệt. Nếu hệ thống vẫn xếp được, phải điều tra liệu resource thực đang dùng infinite capacity, calendar/firming chưa được tích hợp hoặc rule cho phép overlapping không phù hợp.

## 9. Quan hệ với PM: vì sao khoảng dừng phải có nguồn chứng cứ?

Tình huống `nha-may` còn cung cấp bằng chứng bảo trì cho thiết bị **EQ-01**, vị trí **FL-01**, liên quan tới kế hoạch dừng MX-01:

- Mốc bảo dưỡng là **2.000 giờ vận hành**.
- Số đo trước là **1.995 giờ**.
- Số đo thực tế **2.001 giờ** lúc **16:00 ngày 21/06/2026**, nhưng được nhập bù vào SAP lúc **08:00 ngày 22/06/2026**.
- Lượt kiểm tra **cuối ngày 21/06** chỉ thấy 1.995 và chưa phát hiện ngưỡng.
- Lượt kiểm tra **08:15 ngày 22/06** thấy 2.001 và nhận diện đã đến hạn.
- Công việc bảo trì được bố trí vào khoảng dừng đã duyệt **12:00–13:00 ngày 22/06**.

Điểm phân biệt:

| Trường thời gian | Ý nghĩa | Nếu nhầm |
| --- | --- | --- |
| **Measurement timestamp 21/06 16:00** | Thiết bị thực tế đã đạt 2.001 giờ | Có thể suy sai hệ thống biết ngay lúc đo |
| **Entry timestamp 22/06 08:00** | Lúc dữ liệu được ghi vào SAP | Có thể nhầm thành thời điểm máy vừa đạt ngưỡng |
| **Condition check 22/06 08:15** | Lần kiểm thấy đã đến hạn | Có thể nghi sai lịch phát sinh thông báo/lệnh PM |
| **Maintenance reservation 22/06 12:00–13:00** | Khoảng dừng resource cần PP/DS tôn trọng | Có thể xếp lệnh sản xuất chồng downtime |

Cần phân biệt **PM maintenance order/reservation** và **downtime trên PP/DS resource**. Một lệnh PM tồn tại không tự bảo đảm PP/DS đã chặn công suất tương ứng; phải kiểm tra **cơ chế tích hợp lịch bảo trì/capacity** theo thiết kế. Ngược lại, có thể chặn resource để lập lịch dù xử lý chi phí PM đang ở workflow khác. Không dùng riêng việc PM order đã hoàn tất hạch toán làm bằng chứng lịch máy đã được khóa đúng.

Bài này **không tính hoặc cộng chi phí PM** vào lệnh A/B. Chi phí bảo trì trong nhánh nguồn là nghiệp vụ riêng; chỉ lấy **thời điểm và trạng thái máy** làm đầu vào lập lịch hữu hạn.

## 10. Luồng xử lý chức năng từ dữ liệu nguồn đến đề xuất lịch

```mermaid
flowchart TD
    A["Nhu cầu/lệnh: A, B, due time và status"] --> B["Kiểm tra product data, resource MX-01, duration"]
    C["PM/capacity calendar: ca 08–17, dừng 12–13"] --> B
    D["Setup 1 giờ liên tục, không song song"] --> B
    B --> E["Chọn mục tiêu: hai lệnh đúng hạn"]
    E --> F["Chọn priority/sequence heuristic: A trước B"]
    F --> G["Detailed scheduling finite: đặt A, setup, B vào khe thật"]
    G --> H{"Xung đột hoặc trễ?"}
    H -->|Không| I["Đối chiếu 08–12 / 13–14 / 14–17"]
    H -->|Có| J["Alert, kiểm tra thiếu giờ, fixed status, alternative"]
    J --> K["Xin tăng công suất hoặc đổi hạn có phê duyệt"]
    I --> L["Xác nhận lịch và truyền tới thực thi theo quy trình"]
    K --> L
```

### 10.1. Quy trình tám bước đề xuất

**Bước 1 — Khóa bản mô tả yêu cầu.** Ghi mã nhà máy, ngày, timezone, hạn A/B, duration, setup, downtime và mục tiêu. Chốt có/không cho overtime, preemption, alternate resource, firming.

**Bước 2 — Xác minh dữ liệu gốc.** Đọc lệnh A/B và trạng thái, quantity nếu có; kiểm work center/resource, PDS/process duration, shift calendar, shutdown của PM, setup group/matrix, material availability. Không thay dữ liệu source khi chưa có lý do nghiệp vụ.

**Bước 3 — Chọn planning horizon và các lệnh trong phạm vi.** Hai lệnh cần có mặt trong cùng bài toán. Phải biết có lệnh ngoài phạm vi nhưng đã chiếm MX-01 không; ở bài tập giả định **không có hoạt động nào khác**.

**Bước 4 — Đặt mục tiêu và thứ tự ưu tiên.** Vì A hạn 12 và B hạn 17, dùng EDD như chiến lược cơ sở. Nếu mục tiêu thay đổi, ví dụ giảm setup với nhiều nhóm sản phẩm, phân tích tác động hạn giao trước khi đổi rule.

**Bước 5 — Thực hiện heuristic và finite scheduling.** Xem strategy profile, scheduling direction, chế độ finite, resource calendar và cách xử lý fixed/firmed operations. Lưu trạng thái trước/sau. Không giả định heuristic tự “biết” downtime nếu capacity integration chưa đầy đủ.

**Bước 6 — Đọc kết quả ở cấp operation/activity.** Kiểm tra `A 08–12`, `maintenance 12–13`, `setup 13–14`, `B 14–17`; xác định setup có được biểu diễn/chiếm công suất đúng, không overlap hoặc cắt ca.

**Bước 7 — So sánh phương án và stress test.** Đảo thứ tự, thêm downtime 30 phút, thử lệnh gấp 60 phút khi A fixed. Tính tardiness, load/utilization, overcapacity, alerts; không chỉ so số activity đã được xếp.

**Bước 8 — Phê duyệt và bàn giao thực thi.** Nếu đạt, xác nhận hoặc firm theo quyền; nếu không, phê duyệt tăng ca/đổi hạn. Kiểm chứng thay đổi lịch được truyền tới kế hoạch sản xuất/PM và báo cáo mà **không tạo sai hoặc trùng chứng từ**.

### 10.2. Màn hình và báo cáo có thể dùng

Trong môi trường hỗ trợ, có thể sử dụng:

- **Detailed Scheduling Planning Board** để xem thứ tự operations, downtime/setup, resource loading, fixed activities và dịch chuyển.
- **Product View/Resource View** cùng các chức năng kiểm order để đối chiếu nhu cầu, supply và capacity.
- **Alerts/capacity evaluation** để tìm trễ hạn, overlap, thiếu capacity và sự kiện không được phép.
- **PP/production order display** để kiểm thực thi và status; **PM maintenance order/measurement document** để xác định nguồn thời điểm dừng.
- **Integration logs/job/application logs** khi dữ liệu từ PP hoặc PM không đến được bộ lập lịch.

Không dựa vào tên một transaction code duy nhất: SAP APO PP/DS và embedded PP/DS có giao diện, công cụ và cách cấu hình khác nhau. Bằng chứng cần là **mã order/resource, timestamp, trạng thái và kết quả**, không phải ảnh màn hình đơn lẻ.

## 11. Chỉ số để đánh giá thứ tự heuristic đề xuất

### 11.1. Phân biệt feasibility và performance

Một lịch có thể **feasible về resource** nhưng **trễ hạn**, hoặc **đúng hạn trên bản vẽ** nhưng **không feasible** vì chồng bảo trì. Vì vậy KPI phải tách:

| Chỉ số | Cách tính/đọc | Mục tiêu trong ca cơ sở |
| --- | --- | --- |
| **Resource overlap** | Phút hoạt động sản xuất/setup chồng nhau trên tài nguyên đơn | **0 phút** |
| **Downtime conflict** | Phút xếp sản xuất/setup vào khoảng 12:00–13:00 | **0 phút** |
| **Operation continuity** | Có chia A/B/setup thành nhiều phần không được phép? | **Không** |
| **A completion** | Thời điểm kết thúc A | **12:00** |
| **B completion** | Thời điểm kết thúc B | **17:00** |
| **Tardiness A** | `MAX(0, end_A − due_A)` | **0** |
| **Tardiness B** | `MAX(0, end_B − due_B)` | **0** |
| **Total tardiness** | `T_A + T_B` | **0** |
| **Setup time** | Tổng thời gian đổi sản phẩm cần sử dụng máy | **1 giờ** |
| **Net available hours** | Ca trừ downtime | **8 giờ** |
| **Utilization** | Occupied resource hours / available resource hours | **8/8 = 100%** |
| **Slack/spare hours** | Giờ khả dụng trừ giờ đã xếp | **0 giờ** |
| **Unauthorized overtime** | Phút xếp sau 17:00 mà không được phê duyệt | **0 phút** |

Trong công thức tardiness, dùng **timestamp cùng timezone**. Nếu A kết thúc 12:00 đúng hạn 12:00, tardiness bằng **0**. Nếu B kết thúc 17:30, tardiness bằng **30 phút**. **Lateness** có thể là giá trị âm khi kết thúc trước hạn, khác **tardiness** luôn không âm.

### 11.2. Tính quan trọng của tải theo từng đoạn ca

Chỉ số `8 giờ nhu cầu / 8 giờ khả dụng = 100%` không quyết định thứ tự. Với downtime chia ca thành hai đoạn **4 giờ + 4 giờ**:

- Đoạn 08–12 vừa đủ cho A **4 giờ**.
- Đoạn 13–17 vừa đủ cho setup **1 giờ** và B **3 giờ**.

Nếu chỉ kiểm load toàn ca mà không kiểm **độ liên tục** và **vị trí downtime**, heuristic có thể đề xuất B trước A rồi vi phạm hạn A. Những ràng buộc thời gian phải được kiểm ở **cấp activity/time interval**, không chỉ tại mức đơn hàng tổng hợp.

### 11.3. Không tính giả tạo KPI khi thiếu dữ kiện

Bộ dữ liệu có **không cung cấp** đơn giá sản xuất của A/B, setup cost, trọng số ưu tiên khách hàng, số lượng WIP, thứ tự công đoạn khác hay resource thứ hai. Do đó **không được** suy ra total cost, weighted tardiness theo giá trị đơn hàng, hoặc lịch trên resource thay thế. Nếu muốn đánh giá thêm, đó phải là **tình huống giả lập mới với đầu vào được duyệt riêng**, không thêm vào đáp án của `nha-may`.

## 12. Các lỗi thường gặp khi chọn heuristic và so kết quả

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đúng |
| --- | --- | --- |
| Heuristic xếp A vào 11:00–15:00 | Bỏ qua downtime 12:00–13:00 hoặc cho preemption | Xem resource calendar, finite mode, tính không chia công đoạn |
| B nằm trước A dù A hạn sớm | Rule dùng SPT/FIFO/priority khác, due-date field bị thiếu/sai | Đọc sort criterion, order fields và strategy profile |
| A đúng hạn nhưng B chạy cùng A | Resource capacity >1 hoặc infinite scheduling | Kiểm resource mode, số capacity, overlap alert |
| B 13:00–16:00 không có setup | Thiếu hoặc không áp dụng setup time/matrix | Xem setup group, transition A→B, occupied time |
| Setup bị xếp 12:00–13:00 | Downtime không chặn setup activity hoặc calendar sai | Kiểm calendar và resource occupation |
| Setup 30 phút thay vì 1 giờ | Master/setup matrix lệch hoặc scale sai | So dữ liệu nguồn, conversion và profile |
| A bị dịch dù đã fixed | Firming không được bảo vệ hoặc heuristic mode cho reschedule | Kiểm fixed status, planning mode và log thay đổi |
| Thêm lệnh gấp nhưng không báo quá tải | Infinite capacity, giảm duration, thay ca/priority ngầm | Đối chiếu nguyên 8 giờ ròng và activity intervals |
| Sau downtime tăng, B vẫn kết thúc 17:00 | Hệ thống chưa nhận resource calendar mới hoặc đã bỏ setup | Kiểm lịch mới, change timestamp, rerun và kết quả |
| B chạy 17:00–17:30 không phê duyệt | Calendar chứa overtime chưa được duyệt hoặc violation không được xử lý | So approved shifts, capacity exceptions và approval |
| B bị đẩy sang “ca sau” nhưng lại báo giờ cụ thể không có dữ liệu | Dự đoán từ lịch mẫu thay vì resource availability thật | Đọc calendar ca kế tiếp, order due date và thông báo giao |
| Máy dừng bảo trì nhưng PP/DS vẫn thấy available | PM order chưa tích hợp capacity lock | Kiểm maintenance reservation và resource calendar |
| Hệ thống đã vượt 2.000 giờ nhưng check trước đó không cảnh báo | Measurement nhập trễ và condition check chạy trước nhập | So measurement timestamp, entry time, check run time |
| Ngày hạn chênh một giờ | Nhầm timezone/UTC hoặc nhập deadline sai | So local datetime, offset và giao diện |
| Lệnh đã bắt đầu vẫn bị tự xếp lại | Status xác nhận/thực thi không được bảo vệ | So actual confirmation, fixed operations và cách rerun |
| Tối ưu setup làm A trễ | Objective cho setup ưu tiên hơn service-level | Ghi rõ trọng số và điều kiện hạn giao trong tiêu chí nghiệm thu |
| Bảng tổng tải đạt 100% nhưng kế hoạch không chạy được | Thiếu kiểm đoạn thời gian/operation continuity | Xem Gantt, downtime, setup, alert tại từng interval |
| Bản chạy UAT và production khác kết quả | Master/calendar/strategy profile hoặc planning version khác | Ghi config version, client, timestamp và so input |

**Trình tự điều tra:** yêu cầu nghiệm thu → tập lệnh → order/due status → PDS/duration → resource/calendar → setup → strategy/heuristic → output intervals → alerts → integration với PM/PP.

## 13. UAT: kiểm tra chiến lược và thứ tự lệnh

| ID | Test/đầu vào | Kết quả kỳ vọng |
| --- | --- | --- |
| **T01 – Calendar ca** | MX-01, 08:00–17:00 | Gross shift 9 giờ |
| **T02 – Bảo trì** | Downtime 12:00–13:00 | Net capacity **8 giờ**, không xếp sản xuất/setup vào downtime |
| **T03 – Tải hữu hạn** | Máy đơn, không parallel | Không có hai activities chồng nhau |
| **T04 – Continuity** | A 4 giờ, B 3 giờ liên tục | Không chia A hoặc B qua downtime |
| **T05 – Setup duration** | Đổi A→B một giờ | Setup chiếm đủ **60 phút liên tục** |
| **T06 – EDD sequence** | A hạn 12:00, B hạn 17:00 | A được ưu tiên trước B |
| **T07 – Lịch chuẩn** | A rồi B, downtime và setup đúng | A **08–12**, setup **13–14**, B **14–17** |
| **T08 – Due-date pass** | Lịch chuẩn | A và B trễ **0 phút** |
| **T09 – Utilization** | Lịch chuẩn | Occupied 8h / available 8h = **100%** |
| **T10 – SPT priority** | B 3h trước A 4h | Heuristic theo SPT ưu tiên B; đánh giá lại hạn A |
| **T11 – Reverse sequence** | B trước A, giữ cùng calendar/setup | A không thể hoàn tất trước 12:00; ghi alert trễ |
| **T12 – Setup qua downtime** | B→A, setup 11–12 trước PM | Chỉ chấp nhận nếu mô hình cho phép trạng thái setup được giữ qua PM; không mặc định |
| **T13 – Extra downtime** | Dừng thêm 13:00–13:30 | Công suất trong ca giảm còn **7,5h**, thiếu **0,5h** |
| **T14 – Overtime approved** | Sau dừng thêm 30m, cho phép tăng ca | Setup **13:30–14:30**, B **14:30–17:30**, trễ B **30m** |
| **T15 – Overtime denied** | Tình huống dừng thêm, không cho OT | B chuyển ca khả dụng tiếp theo; không bịa giờ kết thúc |
| **T16 – Fixed A** | A đã cố định 08–12 | Heuristic không đẩy/dời A trái phép |
| **T17 – Urgent 60m** | Thêm lệnh gấp vào 08–12, A fixed | Báo xung đột, không overlap A |
| **T18 – No spare time** | Chèn lệnh 60m vào ca chuẩn đã đủ 8h | Báo cần năng lực hoặc đổi hạn, không tạo giờ trống giả |
| **T19 – Calendar integration PM** | PM dừng 12–13; PP/DS resource calendar | Resource phải thể hiện downtime đúng hoặc báo thiếu tích hợp |
| **T20 – Late measurement** | 1.995→2.001; đo 21/06 16h, nhập 22/06 08h | Check cuối 21/06 chưa thấy; check 22/06 08:15 thấy đến hạn |
| **T21 – Rerun after change** | Update downtime rồi chạy lại heuristic | Kết quả cập nhật, không giữ lịch B 14–17 không khả thi |
| **T22 – Planning horizon** | Chỉ có A/B thuộc phạm vi thử | Không bỏ sót, không thêm lệnh khác không có trong case |
| **T23 – Material readiness** | Khi kiểm trường vật tư ngoài lịch | Nếu thiếu readiness thật, báo riêng; không tự giả định từ bài số |
| **T24 – Strategy profile version** | So kết quả hai heuristic/profile | Lưu đủ sort/finite/fixed settings và cảnh báo |
| **T25 – No duplicate posting** | Cập nhật lịch sau khi một operation đã được xác nhận | Không nhân đôi GI/confirmation/FI/CO; bảo vệ actual |
| **T26 – Approval/release** | Phương án OT hoặc dời hạn | Có xác nhận của chủ nghiệp vụ trước khi phát hành lịch |
| **T27 – Timezone** | Ghi giờ Việt Nam của các hoạt động | Start/end và due date không lệch vì UTC conversion |
| **T28 – Post-change regression** | Sau sửa calendar/strategy | Lịch cơ sở vẫn đạt A12, B17; ngoại lệ vẫn cảnh báo đúng |

**Kịch bản UAT** cần ghi: nhà máy, resource, order, operation, start/end/due time kèm timezone, processing/setup time, downtime calendar, fixed status, heuristic/strategy, planning horizon, resource availability, expected Gantt, actual Gantt, alerts, kết quả và người phê duyệt. Chỉ ghi **PASS** khi vừa đạt logic nghiệp vụ vừa không vi phạm ràng buộc resource.

## 14. Cách ghi biên bản chọn chiến lược và so phương án

Một biên bản so sánh có thể trình bày ở cấp **strategy test** thay vì chỉ lưu một screenshot:

| Hạng mục | Baseline `A→B` | Đảo `B→A` | Dừng thêm 30 phút |
| --- | --- | --- | --- |
| Resource/ngày | MX-01, 22/06/2026 | Cùng resource/ngày | Cùng resource/ngày |
| Shift | 08–17 | 08–17 | 08–17 |
| Downtime | 12–13 | 12–13 | **12–13:30** |
| Processing | A4h, B3h | Không đổi | Không đổi |
| Setup | 1h liên tục | 1h liên tục | 1h liên tục |
| Thứ tự | **A trước B** | **B trước A** | A trước B |
| A kết thúc | **12:00** | Không thể đúng 12:00 | **12:00** |
| B kết thúc | **17:00** | B có thể hoàn tất trước hạn | **17:30** nếu được duyệt OT |
| Due compliance | **2/2 đúng hạn** | A trễ | A đúng, B trễ 30m nếu OT |
| Capacity issue | Không | Phải kiểm lịch setup/độ trễ | Thiếu 30m ca chuẩn |
| Quyết định | **Chọn** | **Không chọn** cho mục tiêu hạn A/B | Chỉ chọn khi có quyết định xử lý trễ/OT |

**Điều kiện công bằng:** các cột chỉ khác những biến được ghi rõ. Ở cột đảo thứ tự, nếu mô hình setup không cho duy trì trạng thái qua bảo trì thì không khẳng định lịch hoàn thành A lúc 17:00 như một kết quả thực tế chắc chắn; phải xem simulation. Ở cột dừng thêm, kết quả 17:30 chỉ có nghĩa nếu **overtime đến 17:30 được phê duyệt**.

Mẫu ghi kết luận:

> Theo dữ liệu `nha-may` ngày 22/06/2026, MX-01 có 8 giờ công suất ròng, nhu cầu A+B+setup đúng 8 giờ. Chiến lược ưu tiên hạn gần nhất đặt A 08:00–12:00, setup 13:00–14:00 và B 14:00–17:00, không overlap và không trễ hạn. Thứ tự B→A không đáp ứng hạn A. Khi dừng máy thêm 30 phút, B chỉ có thể xong 17:30 nếu có tăng ca được duyệt; nếu không, phải dời B sang ca khả dụng tiếp theo. Không thể chèn lệnh gấp 60 phút trong khoảng A đã cố định.

Đây là **kết luận của dữ liệu bài tập**, không phải cam kết rằng một heuristic bất kỳ sẽ trả về chính xác lịch trên khi resource/PDS/setup chưa cấu hình đầy đủ.

## 15. Checklist nghiệm thu và câu hỏi tự kiểm tra

- [ ] Đã xác định mục tiêu: **đúng hạn A/B**, không chạy song song, không chồng bảo trì, không chia hoạt động.
- [ ] Đã chốt resource MX-01, ngày 22/06/2026, timezone Việt Nam, shift 08:00–17:00.
- [ ] Đã nhận đúng downtime 12:00–13:00 và nguồn PM/reservation, không coi PM order tự tạo capacity block khi chưa kiểm tích hợp.
- [ ] A có **4 giờ**, hạn **12:00**; B **3 giờ**, hạn **17:00**; setup **1 giờ liên tục**.
- [ ] Dữ liệu resource/PDS/order status/firming và setup settings được xác minh.
- [ ] Heuristic/priority rule và detailed scheduling strategy được ghi đầy đủ, không gọi heuristic là optimizer.
- [ ] Lịch cơ sở **A 08–12 → PM 12–13 → setup 13–14 → B 14–17** được kiểm ở cấp activity.
- [ ] Resource occupancy **8/8 giờ**, overlap **0**, tardiness **0**; không tự tạo giờ dự phòng.
- [ ] Thứ tự B→A bị nhận diện **không đạt hạn A**; xem điều kiện giữ setup qua maintenance nếu mô phỏng reverse.
- [ ] Extra downtime 30 phút được tính thành thiếu 0,5 giờ; B 17:30 chỉ khi OT hợp lệ.
- [ ] Nếu không cho OT, B chuyển **ca khả dụng tiếp theo**, không suy giờ ca sau khi thiếu calendar.
- [ ] Lệnh A fixed không bị dịch và lệnh gấp 60 phút không được chèn chồng 08–12.
- [ ] Alerts, lịch trước/sau, timestamp và biên bản phê duyệt được lưu làm bằng chứng.
- [ ] Regression sau thay đổi chiến lược/calendars không làm sai xác nhận production, material movement hoặc FI/CO.
- [ ] Các nhánh lắp ráp, phối trộn, kho, giá thành trong bộ thực hành được **giữ độc lập**, không cộng số liệu không liên quan vào chỉ số lịch.

**Câu hỏi tự kiểm tra:**

1. Vì sao `4 giờ A + 1 giờ setup + 3 giờ B = 8 giờ` chưa đủ để khẳng định một lịch là hợp lệ?
2. Nếu EDD ưu tiên A và SPT ưu tiên B, phương án nào đáp ứng cả hai hạn trong tình huống và vì sao?
3. Trong ca cơ sở, vì sao setup phải đặt 13:00–14:00 chứ không thể dùng 12:00–13:00?
4. Khi đổi thứ tự B→A, điều kiện nào làm A chắc chắn không thể kết thúc trước 12:00?
5. Tại sao lịch B 14:30–17:30 không thể được chấp nhận khi chưa phê duyệt overtime?
6. Vì sao A fixed 08:00–12:00 khiến lệnh gấp 60 phút không thể được chèn vào chính khoảng đó?
7. Việc thiết bị EQ-01 đạt 2.001 giờ lúc 16:00 ngày 21/06 nhưng nhập dữ liệu lúc 08:00 ngày 22/06 ảnh hưởng thế nào đến lần kiểm tra cuối ngày 21/06 và lần kiểm tra 08:15 ngày 22/06?
8. Khi một heuristic đề xuất lịch khác với lịch đạt của bài tập, những dữ liệu/config nào phải so trước khi quy kết thuật toán sai?

**Điểm cốt lõi:** **chọn chiến lược** là chọn cách ưu tiên phục vụ mục tiêu; **đánh giá heuristic** là kiểm kết quả từng hoạt động trên calendar/resource thật, gồm setup, downtime, fixed operations và due date. Với `nha-may`, thứ tự **A trước B** là phương án đạt điều kiện ca gốc, nhưng không còn đủ giờ khi bảo trì kéo dài. SAP Functional phải chứng minh lịch bằng **từng khoảng thời gian, cảnh báo, dữ liệu nguồn và phê duyệt**, không chấp nhận một thứ tự lệnh chỉ vì được hệ thống tự đề xuất.
