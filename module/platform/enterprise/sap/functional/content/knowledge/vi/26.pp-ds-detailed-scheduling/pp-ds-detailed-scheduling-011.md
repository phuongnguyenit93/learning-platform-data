# Thực hành chọn thứ tự hai lệnh trên máy MX-01 để đáp ứng cả hai hạn giao

## 1. Mục tiêu và phạm vi của bài thực hành

Trong **SAP PP/DS (Production Planning and Detailed Scheduling)**, lập lịch chi tiết không chỉ là đặt hai thanh lệnh lên biểu đồ Gantt. Chuyên viên Functional cần chứng minh máy có đủ **công suất hữu hạn**, lịch có xét **khoảng dừng**, thứ tự lệnh có xét **thời gian đổi sản phẩm**, và **thời điểm hoàn tất từng lệnh không muộn hơn hạn giao**. Kết quả còn phải đối chiếu được với dữ liệu của lệnh, tài nguyên, lịch nhà máy và các cảnh báo.

Bài thuộc chương **Lập lịch chi tiết SAP PP/DS** của mô-đun **SAP_FUNCTIONAL**. Mô-đun rèn luyện khả năng cấu hình và kiểm chứng các quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics, cũng như đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Ở bài này, trọng tâm là **kiểm chứng quyết định lập lịch trên nguồn lực sản xuất**, không tự tạo goods movement hay hạch toán FI/CO chỉ vì đã kéo thả một lệnh.

Tình huống lấy từ **PRACTICE_CONTEXT_ID = nha-may**, phần **“Lập lịch hữu hạn và bảo trì”** của bộ dữ liệu nhà máy NM01. Chỉ sử dụng những dữ kiện thuộc nhánh lập lịch liên quan đến máy **MX-01**, hai lệnh **A/B**, khoảng bảo trì và thử thay đổi năng lực. **Không cộng số liệu WIP, nguyên vật liệu, đồng sản phẩm, chi phí bảo trì hoặc các nhánh nhà máy độc lập** vào phép tính lập lịch hai lệnh.

Sau bài học, người học cần:

1. Chuyển đề bài thời gian thành **ràng buộc lập lịch có thể kiểm tra được**.
2. Tính **khả năng sử dụng tài nguyên MX-01** và mức tiêu thụ công suất của hai lệnh cùng thao tác đổi sản phẩm.
3. So sánh đủ **hai thứ tự A → B và B → A** mà không cho phép các thao tác chạy chồng hoặc bị ngắt.
4. Lập và kiểm lịch **A 08:00–12:00 → đổi sản phẩm 13:00–14:00 → B 14:00–17:00**.
5. Phân biệt **ngày sẵn sàng, hạn hoàn tất, bắt đầu, kết thúc, setup, downtime và tardiness**.
6. Xử lý đúng khi dừng máy kéo dài **30 phút** hoặc có yêu cầu chèn một lệnh gấp **60 phút**.
7. Lưu bằng chứng từ PP/DS và lấy xác nhận của điều độ/chủ quy trình trước khi phát hành lịch.

> **Giới hạn hệ thống:** Trong SAP S/4HANA với chức năng PP/DS hoặc giải pháp SAP APO PP/DS, tên ứng dụng, giao dịch, menu, thuật toán heuristics/optimizer và cách quản lý setup/downtime có thể khác nhau theo phiên bản, loại order và cấu hình. Các thao tác mô tả ở đây là quy trình kiểm chứng nghiệp vụ; không khẳng định một lệnh có sẵn tính năng nào nếu chưa xác minh hệ thống thực tế.

## 2. Đọc đề bài và khóa toàn bộ dữ kiện đầu vào

### 2.1. Bảng thông số không được tự thay

| Thành phần | Dữ kiện được giao | Ý nghĩa kiểm thử |
|---|---|---|
| Nhà máy | **NM01** | Phạm vi dữ liệu tình huống |
| Ngày lập lịch | **22/06/2026**, giờ Việt Nam | Mọi mốc giờ trong bài cùng ngày và cùng múi giờ |
| Máy/tài nguyên | **MX-01** | Nguồn lực hữu hạn dùng chung của hai lệnh |
| Ca làm việc | **08:00–17:00** | Tổng thời lượng theo đồng hồ **9 giờ** |
| Dừng bảo trì | **12:00–13:00** | Máy **không sẵn sàng** trong 1 giờ |
| Khả năng chạy song song | **Không** | Máy tại một thời điểm chỉ xử lý một hoạt động |
| Lệnh **A** | Thời gian chạy **4 giờ**, hạn **12:00** | Phải hoàn tất A không muộn hơn 12:00 |
| Lệnh **B** | Thời gian chạy **3 giờ**, hạn **17:00** | Phải hoàn tất B không muộn hơn 17:00 |
| Đổi sản phẩm | **1 giờ liên tục** | Chỉ khi chuyển giữa hai loại sản phẩm; tiêu thụ năng lực MX-01 trong bài |
| Sẵn sàng của A/B | **Cả hai sẵn sàng từ đầu ca** | Không có chờ vật tư hay phê duyệt trước khi chạy |
| Tính liên tục | **Mỗi công đoạn phải chạy liên tục** | Không được ngắt A/B qua khoảng dừng bảo trì |
| Các công đoạn khác | Không được nêu | Không tự thêm setup ban đầu, thêm máy, nhân lực hay overtime |

**Giả định giải bài:** mỗi lệnh trong bài có đúng một công đoạn cần đặt trên MX-01; chuyển từ A sang B hoặc B sang A cần cùng một khoảng setup **1 giờ liên tục**. Không có setup trước lệnh đầu tiên vì đề bài chỉ yêu cầu **đổi sản phẩm** giữa hai lệnh. Khi triển khai thực tế, cần xác minh setup state ban đầu và setup matrix; nếu hệ thống yêu cầu initial setup thì phải bổ sung dữ kiện và tính lại, không tiếp tục dùng kết quả 17:00 một cách máy móc.

**Điểm cần tách biệt:** tập dữ liệu nhà máy còn có thiết bị bảo trì **EQ-01** ở vị trí **FL-01** và lệnh **PM-22**. Đề lập lịch đã cho rõ downtime **12:00–13:00 của MX-01**. Không tự kết luận EQ-01 chính là MX-01 nếu **equipment–resource assignment** chưa được xác nhận. Lịch PP/DS phải thấy đúng downtime của resource, bất kể thông báo PM nằm ở hệ thống nào; không đem **chi phí PM-22** cộng vào thời gian sản xuất của A/B.

### 2.2. Không lẫn các khái niệm thời gian

| Thuật ngữ | Ý nghĩa | Giá trị trong bài |
|---|---|---|
| **Release/ready time** | Lúc lệnh có thể bắt đầu về mặt dữ liệu và vật tư | A và B đều có thể bắt đầu **08:00** |
| **Processing duration** | Thời lượng chạy công đoạn không được ngắt | A: **4 giờ**, B: **3 giờ** |
| **Setup/changeover duration** | Thời lượng chuẩn bị máy khi đổi sản phẩm | **1 giờ liên tục** |
| **Resource availability** | Các khoảng máy có thể nhận hoạt động | **08:00–12:00** và **13:00–17:00** |
| **Resource downtime** | Khoảng cấm lập lịch trên máy | **12:00–13:00** |
| **Due time** | Hạn hoàn tất | A: **12:00**, B: **17:00** |
| **Scheduled start/finish** | Kết quả gán hoạt động lên lịch | Cần tính và kiểm chứng |
| **Lateness** | Thời điểm hoàn tất trừ hạn | Có thể âm, 0 hoặc dương |
| **Tardiness** | Phần trễ dương, max(0, lateness) | 0 nếu hoàn tất đúng/trước hạn |

Ngày đến hạn không phải ngày bắt đầu; một lệnh bắt đầu **trước hạn** vẫn có thể hoàn thành **sau hạn**. Trong PP/DS, kiểm cả hoạt động trên resource và **order/customer requirement date** để bảo đảm ngày giao thực sự tương thích với ngày hoàn tất sản xuất, chưa kể kiểm định chất lượng, đóng gói hoặc vận chuyển nếu quy trình thực tế cần. Bài này coi hạn 12:00/17:00 là **hạn hoàn tất công đoạn/lệnh** theo dữ kiện được giao; không tự cộng thời gian vận chuyển chưa nêu.

## 3. Xây dựng lịch công suất hữu hạn của MX-01

### 3.1. Tách ca 9 giờ thành thời gian sử dụng được

Ngày 22/06 có một ca:

~~~text
08:00                 12:00    13:00                 17:00
|------ 4 giờ ---------|-- PM --|------ 4 giờ ---------|
       SẴN SÀNG        KHÔNG          SẴN SÀNG
~~~

Các phép kiểm:

\[
\begin{aligned}
\text{Gross shift} &= 17{:}00-08{:}00=9\text{ giờ},\\
\text{Downtime} &= 13{:}00-12{:}00=1\text{ giờ},\\
\text{Net available} &=9-1=8\text{ giờ},\\
\text{Processing A+B} &=4+3=7\text{ giờ},\\
\text{Setup between products} &=1\text{ giờ},\\
\text{Required capacity} &=7+1=8\text{ giờ}.
\end{aligned}
\]

Vì vậy **tổng công suất ròng bằng đúng tổng thời lượng cần sử dụng**. Trên hai khoảng sẵn sàng, toàn bộ **8 giờ** đã được phân bổ nếu tìm được thứ tự khả thi; **không có slack** để thêm một hoạt động khác.

**Lưu ý:** điều kiện tổng \(\text{available}=\text{required}\) chỉ là **điều kiện cần**. Nó không chứng minh lịch khả thi, vì thứ tự, mốc bảo trì và hạn giao có thể khiến những khoảng thời gian **không thể ghép** cho hoạt động liên tục. Phải đặt từng khối công việc lên trục thời gian.

### 3.2. Công suất thô và công suất hữu hạn

Nếu dùng **infinite scheduling**, hệ thống có thể đề xuất hai lệnh cùng chiếm MX-01 hoặc đi xuyên downtime mà không giới hạn năng lực; lịch như vậy không đáp ứng đề bài. Với **finite scheduling**, một resource chỉ nhận các hoạt động phù hợp năng lực, ca và downtime.

| Kiểm tra | Phải đạt |
|---|---|
| Machine capacity | **Một hoạt động tại một thời điểm** |
| Working time | Chỉ trong **08:00–12:00, 13:00–17:00** |
| Maintenance interval | Không có processing hay setup chồng **12:00–13:00** |
| Processing continuity | A chiếm liên tục **4 giờ**; B liên tục **3 giờ** |
| Sequence-dependent setup | Khi đổi A↔B, phải có **1 giờ liên tục** |
| Material and order readiness | Hai lệnh đều ready lúc **08:00** theo dữ kiện |
| Due dates | A hoàn tất **≤ 12:00**; B hoàn tất **≤ 17:00** |

Trong hệ thống thật, cần xác nhận dữ liệu lịch ca, factory calendar, shift definition, resource capacity, downtime, operation duration, setup group/setup matrix và **finite planning mode**. Một resource được hiển thị trên Planning Board chưa chắc đang bị áp giới hạn hữu hạn nếu cài đặt lập lịch không đúng.

## 4. Chứng minh thứ tự A → B đáp ứng cả hai hạn

### 4.1. Tại sao A bắt buộc chạy ngay đầu ca?

Lệnh **A cần 4 giờ liên tục** và phải hoàn tất **12:00**. Khoảng làm việc trước bảo trì là **08:00–12:00**, cũng chỉ dài 4 giờ.

\[
\text{Latest start(A)}
= 12{:}00 - 4\text{ giờ}
= 08{:}00.
\]

Không thể bắt đầu A lúc 08:30 vì khi đó muốn hoàn tất lúc 12:30 sẽ **đi qua downtime**, vi phạm điều kiện chạy liên tục. Cũng không thể chia A thành 08:00–11:00 rồi 13:00–14:00 vì đề bài **không cho phép ngắt công đoạn**.

Do đó, nếu muốn đáp ứng hạn A trong ca này, **A phải chiếm toàn bộ 08:00–12:00**.

### 4.2. Thời gian setup và B còn lại

Sau A kết thúc lúc **12:00**, máy nghỉ bảo trì đến **13:00**. Khoảng **12:00–13:00** đã bị chiếm bởi downtime nên **không được tính đồng thời thành 1 giờ đổi sản phẩm** trong bài.

Đổi sản phẩm phải diễn ra **13:00–14:00**; B cần 3 giờ liên tục:

\[
\begin{aligned}
\text{Setup} &: 13{:}00\rightarrow14{:}00,\\
\text{B} &: 14{:}00\rightarrow17{:}00,\\
\text{Finish(A)} &=12{:}00,\\
\text{Finish(B)} &=17{:}00.
\end{aligned}
\]

Cả hai hoàn tất **đúng hạn**, không sớm và cũng không trễ.

### 4.3. Bảng lịch chính thức đề xuất

| Khoảng giờ 22/06/2026 | Nội dung | Trạng thái resource | Kết quả |
|---|---|---|---|
| **08:00–12:00** | **Chạy lệnh A**, 4 giờ | MX-01 bận | A hoàn tất **12:00**, đúng hạn |
| **12:00–13:00** | **Dừng bảo trì**, 1 giờ | MX-01 không sẵn sàng | Không chạy A/B, không làm setup |
| **13:00–14:00** | **Đổi sản phẩm A → B**, 1 giờ liên tục | MX-01 bận | Đủ thời lượng setup |
| **14:00–17:00** | **Chạy lệnh B**, 3 giờ | MX-01 bận | B hoàn tất **17:00**, đúng hạn |

~~~text
Hình 1. Gantt hữu hạn trên máy MX-01 (22/06/2026, giờ Việt Nam)

          08       09       10       11       12       13       14       15       16       17
MX-01     |======== A: 4 giờ ========|-- PM --|-- SETUP --|======= B: 3 giờ =======|
          08:00                   12:00     13:00       14:00                    17:00

Due(A): 12:00  -> Finish(A): 12:00 -> Tardiness = 0
Due(B): 17:00  -> Finish(B): 17:00 -> Tardiness = 0
~~~

**Chú giải:** mỗi ký hiệu là mốc khái niệm, không phải tỷ lệ ký tự đo thời gian của một ứng dụng SAP. Khi xem Planning Board thực tế, đối chiếu **tooltip/operation detail** để xác minh đến phút, không lấy kích thước thanh vẽ thay cho giá trị start/finish.

### 4.4. Các chỉ số tự kiểm tra

| Chỉ số | Công thức | Kết quả |
|---|---|---:|
| Tổng thời gian trong ca | 17 − 08 | **9 giờ** |
| Dừng bảo trì | 13 − 12 | **1 giờ** |
| Công suất sẵn sàng | 9 − 1 | **8 giờ** |
| Processing hai lệnh | 4 + 3 | **7 giờ** |
| Setup | 1 | **1 giờ** |
| Thời gian resource có hoạt động | 7 + 1 | **8 giờ** |
| Mức chiếm dụng công suất ròng | 8 / 8 | **100%** |
| Tỷ phần chạy sản xuất trong công suất ròng | 7 / 8 | **87,5%** |
| Tỷ phần setup trong công suất ròng | 1 / 8 | **12,5%** |
| Idle capacity trong khoảng sẵn sàng | 8 − 8 | **0 giờ** |
| Tardiness A và B | max(0, finish − due) | **0, 0** |

Mức chiếm dụng **100%** ở đây tính trên **công suất ròng sau downtime**, bao gồm setup. Không nhầm với **tỷ lệ vận hành sản xuất** 7/8. Nếu mẫu KPI tính theo cả 9 giờ ca, tỷ lệ chiếm dụng 8/9 ≈ **88,89%**; phải ghi **mẫu số** khi trình bày báo cáo.

## 5. Thử đảo thứ tự B → A và chứng minh không đạt

Khi chỉ có hai lệnh với một bước setup, ta có đúng **hai thứ tự** cần kiểm: **A → B** và **B → A**. Đề yêu cầu đáp ứng **cả hai hạn**, nên tiêu chí đầu tiên là **tính khả thi**, không phải chọn thứ tự cho tổng thời gian chạy nhỏ hơn.

### 5.1. Lịch sớm nhất nếu ưu tiên B

Vì cả hai đã sẵn sàng lúc đầu ca, B có thể bắt đầu **08:00**, cần 3 giờ:

| Khoảng giờ | Hoạt động | Nhận xét |
|---|---|---|
| **08:00–11:00** | B, 3 giờ | B hoàn tất **11:00**, trước hạn 17:00 |
| **11:00–12:00** | Đổi sản phẩm B → A, 1 giờ | Setup liên tục, kết thúc trước bảo trì |
| **12:00–13:00** | Dừng bảo trì | Không thể chạy A |
| **13:00–17:00** | A, 4 giờ | A hoàn tất **17:00**, muộn hạn 12:00 |

~~~text
Hình 2. Lịch đảo thứ tự, hợp lệ về máy nhưng không hợp lệ về hạn giao

08:00       11:00       12:00       13:00                      17:00
|-- B: 3h --|-- SETUP --|-- PM --|---------- A: 4h ----------|
             B due: 17:00 (đạt)
                                    A due: 12:00 (TRỄ 5 GIỜ)
~~~

Lateness của A là \(17{:}00-12{:}00=+5\text{ giờ}\); **tardiness của A = 5 giờ**. B hoàn tất 11:00, tức **sớm 6 giờ** so với hạn 17:00, nhưng sự sớm của B **không bù được vi phạm hạn của A** nếu mục tiêu là đáp ứng cả hai lệnh.

Đặt setup sau bảo trì thay vì 11:00–12:00 còn làm A bắt đầu 14:00, kết thúc 18:00, nằm **ngoài ca 17:00** và trễ A tới 6 giờ nếu cho phép overtime. Vì vậy lịch B → A ở bảng trên đã là một cách đặt **sớm nhất** có thể của thứ tự này theo các giả định.

### 5.2. Bảng so sánh quyết định

| Chỉ tiêu | **A → B** | **B → A** |
|---|---|---|
| Lệnh đầu | A, 08:00–12:00 | B, 08:00–11:00 |
| Setup | 13:00–14:00 | 11:00–12:00 |
| Dừng máy | 12:00–13:00 | 12:00–13:00 |
| Lệnh sau | B, 14:00–17:00 | A, 13:00–17:00 |
| Hoàn tất A | **12:00** | **17:00** |
| Hoàn tất B | **17:00** | **11:00** |
| A trễ | **0 giờ** | **5 giờ** |
| B trễ | **0 giờ** | **0 giờ** |
| Thời lượng dùng resource | 8 giờ ròng | 8 giờ ròng |
| Vi phạm ca/downtime | Không | Không (nếu setup 11:00–12:00) |
| **Đáp ứng cả hai hạn** | **CÓ** | **KHÔNG** |

**Quyết định:** chọn **A trước B**. Đây là **thứ tự duy nhất trong hai thứ tự khả dĩ** có thể đáp ứng cả hạn 12:00 của A và 17:00 của B, với những điều kiện được giao.

### 5.3. Vì sao “lệnh nào đến hạn trước làm trước” cần được kiểm chứ không chỉ học thuộc?

Quy tắc **earliest due date (EDD)** sẽ ưu tiên A vì A có hạn 12:00, B hạn 17:00; trong tình huống này, EDD đưa ra đáp án đúng. Tuy nhiên, trên các bài toán khác có **setup phụ thuộc thứ tự, nhiều tài nguyên, vật tư đến trễ hoặc hoạt động có ràng buộc trước–sau**, EDD không tự đảm bảo lịch khả thi hay tối ưu. Phải kiểm **công suất hữu hạn + lịch ca + downtime + setup + due date**. Bài học này có lợi thế chỉ hai lệnh nên có thể **liệt kê toàn bộ phương án** và chứng minh trực tiếp.

## 6. Ánh xạ dữ kiện sang SAP PP/DS để cấu hình và kiểm chứng

### 6.1. Những đối tượng cần xác minh

| Nghiệp vụ | Đối tượng SAP PP/DS hoặc nguồn liên quan | Cần kiểm cụ thể |
|---|---|---|
| Nguồn lực máy | Resource/work center và liên kết PP/DS theo triển khai | Resource **MX-01**, capacity hữu hạn, không chạy song song |
| Lịch làm việc | Factory calendar, shifts/resource available capacity | 22/06/2026, **08:00–17:00** |
| Dừng máy | Downtime/capacity reduction hoặc event được tích hợp | **12:00–13:00** thực sự làm MX-01 không sẵn sàng |
| Hoạt động A | Planned/production order và operation tương ứng | **4 giờ liên tục**, ready 08:00, finish hạn 12:00 |
| Hoạt động B | Order/operation tương ứng | **3 giờ liên tục**, ready 08:00, finish hạn 17:00 |
| Setup | Setup group, setup matrix/changeover rule hoặc setup operation | **A → B = 1 giờ**; **B → A = 1 giờ** trong ca bài học |
| Quan hệ tài nguyên | Resource assignment trong production data structure/PDS hoặc mô hình tương ứng | Hai lệnh cùng dùng **MX-01**, không có resource khác được giao |
| Scheduling settings | Finite/infinite mode, time direction, operation handling, time fence | Không vượt capacity hoặc cắt công đoạn qua downtime |
| Giao nhận hạn | Order finish/requirement/pegging dates | A ≤ 12:00, B ≤ 17:00 theo phạm vi đề bài |
| Bằng chứng | Planning Board, order operation details, scheduling messages/alerts | Start, finish, overlap, delay, setup, resource load |

**Các mã A và B ở đây là tên lệnh trong dữ liệu thực hành**, không phải số order SAP được cung cấp. Khi chạy trên hệ thống, người học phải nhập/tra đúng **document ID thực tế** và lưu vào evidence; không bịa số production order trong hồ sơ nghiệm thu.

### 6.2. Điều kiện tiên quyết trước khi kéo lệnh

1. Xác minh **đúng system/client và planning version** (nếu áp dụng); kiểm ngày/múi giờ hiển thị và factory calendar.
2. Cả A/B đã **sẵn sàng** theo dữ liệu bài học; với hệ thống thật, kiểm trạng thái order, nguyên vật liệu và các ràng buộc resource khác trước khi xác nhận.
3. Đặt **capacity MX-01 = 1** hoặc mô hình tương đương để không có xử lý song song. **Không tăng capacity từ 1 lên 2** chỉ để lịch nhìn vừa.
4. Ghi chính xác **downtime 12:00–13:00**, không xem đây là thời gian rảnh có thể dùng setup.
5. Xác nhận **processing time** của A = 4h, B = 3h, hai hoạt động **không cho chia nhỏ giữa ca** theo quy tắc bài học.
6. Xác nhận **changeover 1h liên tục**; trong thực tế, setup matrix và setup state ban đầu phải phù hợp.
7. Ghi **due date/time** ở đúng đơn vị thời gian: 22/06/2026 lúc 12:00 và 17:00.
8. Chụp **baseline trước lập lịch**: order ID, resource, window, processing/setup, trạng thái fixed/pinned nếu có và alerts hiện tại.

Nếu hệ thống hiện chỉ lưu **ngày 22/06** mà không lưu được **giờ 12:00/17:00**, phải xác định cơ chế bổ sung hạn theo giờ hoặc tài liệu hóa cách kiểm ngoài hệ thống. Không dùng ngày hoàn tất cùng ngày làm bằng chứng tự động đáp ứng hạn **12:00** của A.

## 7. Quy trình thao tác thực hành trên Detailed Scheduling Planning Board

### Bước 1 — Mở đúng khung ngày và tài nguyên

Trong công cụ PP/DS được triển khai (ví dụ **Detailed Scheduling Planning Board** ở các môi trường có chức năng tương ứng), lọc ngày **22/06/2026** và resource **MX-01**. Với SAP APO PP/DS hoặc SAP S/4HANA PP/DS, có thể dùng các giao diện Planning Board khác nhau tùy quyền/release. Quan trọng là **nhìn được các hoạt động chiếm resource theo phút**.

Kiểm trên time axis:

~~~text
Day       : 22/06/2026
Time zone : Asia/Ho_Chi_Minh (UTC+07:00)
Resource  : MX-01
Working   : 08:00-12:00, 13:00-17:00
Blocked   : 12:00-13:00
~~~

Nếu downtime không xuất hiện trong capacity profile hoặc Planning Board, **dừng thử lập lịch** và kiểm tích hợp với thông tin bảo trì hoặc lịch làm việc. Không đặt A/B như thể máy chạy liên tục 9 giờ.

### Bước 2 — Đọc hoạt động A và B thay vì chỉ đọc thanh Gantt

Mở **operation details** của hai lệnh: yêu cầu máy, thời lượng 4h/3h, due time, readiness và trạng thái fixed/locked. Nếu duration được lưu bằng **work** và quy đổi qua resource efficiency/capacity, phải kiểm thời gian hiển thị thực là 4h/3h theo giả định; không chỉ so số 4.000 trong một trường số.

### Bước 3 — Áp lập lịch hữu hạn

Chọn chế độ **finite scheduling/dispatching** phù hợp với hệ thống. Trong bài học:

- A và B phải **không chồng** resource MX-01.
- A và B phải **không nằm trong** downtime.
- Thời gian setup phải là **một khoảng liên tục** và không chồng A/B hoặc downtime.
- Không kéo thời gian chạy xuyên qua ngày/ca khi chưa có quyền overtime.

Nếu thuật toán tự động tạo một kết quả vi phạm, xem **scheduling log/alerts** và xác minh constraint đã bật, không sửa due date chỉ để mất thông báo.

### Bước 4 — Đặt A trước

Dispatch hoạt động A vào **08:00–12:00**. Trên Planning Board hoặc order operation, phải thấy **start(A) = 22/06/2026 08:00** và **finish(A) = 12:00**. Nếu thành 08:00–13:00 do nghỉ 12:00–13:00 bị tính vào duration thì lịch sai với yêu cầu **A chạy liên tục 4h trước hạn 12:00**.

### Bước 5 — Bố trí setup và B

Đặt changeover **13:00–14:00** rồi B **14:00–17:00**. Không đặt setup 12:00–13:00 vì trùng dừng bảo trì; cũng không giả định setup đã được bảo trì thực hiện hộ. Nếu Planning Board không hiển thị setup riêng, phải kiểm trong order/resource details hoặc kết quả scheduling để xác nhận khoảng **1 giờ** đã được giữ.

### Bước 6 — Kiểm đáp ứng hạn và công suất

Đối chiếu ngay:

~~~text
A: ready 08:00 | start 08:00 | finish 12:00 | due 12:00 | delay 0
PM:                         12:00-13:00 | non-available
SETUP A->B:                  13:00-14:00 | 1 hour
B: ready 08:00 | start 14:00 | finish 17:00 | due 17:00 | delay 0
Resource overlap: NONE
Available idle slots: NONE
~~~

Kiểm riêng trạng thái của cả **hai lệnh** thay vì chỉ xem một dòng tổng “schedule completed”. Nếu action dispatch/schedule chỉ thành công kỹ thuật nhưng B có tardiness hoặc quá capacity, kết luận là **FAIL**.

### Bước 7 — Thử đảo thứ tự để chứng minh quyết định

Trong **bản sao/phiên thử nghiệm được phép** của dữ liệu lịch, thử B trước và ghi kết quả B08–11, setup11–12, A13–17. Lưu **A tardiness = 5h**. Sau đó **khôi phục phương án A → B**; không để một ca negative test vô tình trở thành lịch chính thức.

### Bước 8 — Lưu lịch, kiểm propagation và xin phê duyệt

Tùy hệ thống, sau khi dispatch có thể cần **save, propagate planning changes, release order hoặc chuyển cho người điều độ**. Kiểm ngày giờ thực sự được lưu vào đối tượng hợp lệ, cảnh báo sau lưu, thứ tự tài nguyên và status fixed/pinned khi áp dụng. Lấy **xác nhận của người phụ trách lập lịch/sản xuất** trước khi coi lịch được chấp thuận.

Việc lưu lịch PP/DS **không tự động tạo FI posting, MM goods movement, confirmation hay chi phí CO**. Những chứng từ đó chỉ phát sinh khi thực hiện các quy trình sản xuất/thực tế tương ứng.

## 8. Đánh giá các giới hạn và cơ chế PP/DS thường gặp

### 8.1. Finite scheduling không đồng nghĩa optimizer tự chọn đúng mục tiêu nghiệp vụ

Một heuristic có thể ưu tiên lệnh đang cố định, lệnh có ngày sẵn sàng sớm hoặc thứ tự đã có. Optimizer có thể hướng tới tổng độ trễ, setup time hoặc một mục tiêu có trọng số. Với đề này, **điều kiện bắt buộc là không lệnh nào trễ**. Do đó phải:

- Thiết lập **due dates** và priority nếu mô hình cho phép.
- Kiểm liệu có **fixed activities** ngăn dịch lệnh.
- Xác định máy có **finite capacity** trong planning mode đang dùng.
- Xem **setup matrix** có được dùng trong thuật toán không.
- So **actual scheduled results** với bảng tính thủ công.

Nếu phần mềm trả B → A vì giữ nguyên thứ tự một lịch cũ, không thể kết luận “PP/DS tối ưu” khi **A trễ 5 giờ**. Phải xem constraint, objective, penalty, scheduling strategy và cảnh báo.

### 8.2. Order-level và operation-level khác nhau

Nếu lệnh ngoài thực tế gồm nhiều operation, production order finish time có thể khác finish time của operation MX-01 do thời gian chờ, chuyển máy, kiểm tra hoặc bước sau. Trong **bài tập này**, mỗi lệnh chỉ được mô tả bằng một công đoạn trên MX-01; không tự thêm downstream operation. Khi triển khai thật, xác minh **due date** đặt trên customer order, planned order, production order hay operation, và có **transportation/postprocessing time** hay không trước khi kết luận đạt hạn khách hàng.

### 8.3. Downtime nguồn PP/DS so với tình huống bảo trì EAM

Trong tập dữ liệu **nha-may**, có nhánh EAM: thiết bị **EQ-01** tại **FL-01**, số đo **2.001 giờ** lúc 16:00 ngày 21/06 được nhập bù 08:00 ngày 22/06; lịch bảo trì được bố trí **12:00–13:00 ngày 22/06**. Đối với bài chọn hai lệnh, dữ liệu điều độ duy nhất cần áp là **MX-01 không sẵn sàng 12:00–13:00**.

Cần kiểm **asset/resource mapping** nếu doanh nghiệp tích hợp EAM và PP/DS. Không tự cộng chi phí bảo trì hoặc số phụ tùng vào processing duration của A/B; cũng không nói cứ có PM order thì PP/DS tự tạo downtime. Nhiều hệ thống cần **capacity reduction/downtime entry hoặc integration** theo thiết kế.

## 9. Thử biến thể: dừng thêm 30 phút sau 13:00

Đây là **biến thể được nêu trong đúng nhánh lập lịch** của tình huống nha-may. Giữ A cố định **08:00–12:00**, thời gian bảo trì kéo dài đến **13:30** do máy dừng thêm **30 phút** sau 13:00.

### 9.1. Tính công suất còn lại

~~~text
Ca          : 08:00-17:00   = 9,0 giờ
Downtime mới: 12:00-13:30   = 1,5 giờ
Net capacity:               = 7,5 giờ
Nhu cầu A+B+setup            = 8,0 giờ
Thiếu công suất              = 0,5 giờ
~~~

\[
\text{Capacity deficit} =8-7{,}5=0{,}5\text{ giờ}=30\text{ phút}.
\]

Vì A phải xong lúc **12:00**, không thể lấy 30 phút thiếu từ buổi sáng của A. Setup và B đều phải dịch theo máy:

| Hoạt động | Lịch gốc | Khi dừng kéo dài |
|---|---|---|
| A | 08:00–12:00 | **08:00–12:00** (không đổi) |
| Downtime | 12:00–13:00 | **12:00–13:30** |
| Setup A → B | 13:00–14:00 | **13:30–14:30** |
| B | 14:00–17:00 | **14:30–17:30** nếu có overtime |
| Finish B − due B | 0 | **+30 phút** |

**Kết quả:** với sự chấp thuận **tăng ca 30 phút**, B hoàn tất sớm nhất lúc **17:30** và bị trễ hạn 17:00 **30 phút** theo đề. Overtime làm **hoàn thành được công đoạn**, nhưng **không tự biến hạn 17:00 thành đạt**. Điều độ phải báo bên liên quan và có quyết định về hạn giao.

### 9.2. Nếu không được duyệt tăng ca

B không thể hoàn tất **3 giờ liên tục** trong khoảng **14:30–17:00**, vì chỉ còn **2,5 giờ**. Không được chạy 2,5 giờ hôm 22/06 rồi làm tiếp 0,5 giờ hôm sau: đề quy định **công đoạn phải chạy liên tục**.

Cần:

1. Xác nhận **ca khả dụng tiếp theo** cho MX-01 từ lịch thật của nhà máy.
2. Chuyển **toàn bộ 3 giờ B** sang một khoảng liên tục đủ dài trong ca được phê duyệt, có xét setup và resource state.
3. Ghi **ngày giờ hoàn thành mới** sau khi biết lịch ca đó.
4. Thông báo và thương lượng lại hạn giao B, đồng thời cập nhật cảnh báo trễ.

Không tự khẳng định ca kế tiếp bắt đầu lúc 08:00 ngày 23/06, vì **tình huống không cung cấp lịch ca của ngày 23/06**. Một giả định ngoài dữ liệu có thể khiến lịch nhìn hợp lý nhưng sai khả năng máy thực tế.

### 9.3. Negative tests của biến thể 30 phút

| Test | Kỳ vọng |
|---|---|
| Thử đặt setup 13:00–14:00 | **REJECT** do chồng downtime 13:00–13:30 |
| Thử đặt B 14:00–17:00 | **REJECT** vì setup không kết thúc trước 14:00 |
| Thử B 14:30–17:30 khi overtime chưa duyệt | **Không chấp nhận** ngoài ca nếu không có capacity/authorization |
| Thử chia B thành 14:30–17:00 và 0,5 giờ ở ca khác | **REJECT** vì B phải chạy liên tục |
| Có overtime 17:00–17:30 được duyệt | **Kiểm lịch kết thúc 17:30 và tardiness 0,5 giờ**; chưa đạt hạn gốc |

## 10. Thử biến thể: chèn lệnh gấp 60 phút khi A đã cố định

Nhánh nha-may quy định: **nếu A đã cố định, không được chèn lệnh gấp 60 phút vào 08:00–12:00**. Lý do rõ ràng:

- A đang dùng toàn bộ **08:00–12:00** và phải hoàn tất đúng 12:00.
- **12:00–13:00** là downtime, không phải khoảng trống sản xuất.
- **13:00–14:00** là setup cho B.
- B chiếm toàn bộ **14:00–17:00** để đúng hạn 17:00.
- **Net available capacity = 8h** và workload hiện có = **8h**.

~~~text
Trước lệnh gấp:
  Net capacity          = 8 giờ
  Allocated A+setup+B   = 8 giờ
  Free finite capacity  = 0 giờ

Thêm lệnh gấp:
  Required incremental processing = 1 giờ
  Total minimum workload          = 9 giờ
  Capacity deficit                = 1 giờ
~~~

Phép tính **9 giờ** mới chỉ cộng **60 phút processing**; nếu sản phẩm của lệnh gấp khác A/B và còn cần đổi sản phẩm, nhu cầu thực có thể **cao hơn**. Bài không cho setup group của lệnh gấp nên **không tự thêm số setup cụ thể**.

**Không được**:

1. Chèn 60 phút vào A 08:00–12:00 khi A đã fixed, vì sẽ làm trễ hoặc ngắt A.
2. Cho lệnh gấp chạy song song với A/B trên MX-01, vì máy không có năng lực chạy song song.
3. Dùng downtime 12:00–13:00 làm khoảng sản xuất hoặc setup.
4. Xóa setup 1 giờ để tạo khoảng trống giả.
5. Đặt lệnh gấp ngoài 17:00 mà không có lịch ca/OT được duyệt.

**Phương án hợp lệ để đề xuất:** xin **năng lực bổ sung** (overtime hoặc resource thay thế đủ điều kiện, có kiểm công nghệ/vật tư/setup), hoặc **thương lượng lại hạn giao** của một hay nhiều lệnh, trình Process Owner quyết định thứ tự ưu tiên. Không đưa ra một lịch “đạt cả ba lệnh” nếu thiếu dữ kiện và phê duyệt.

## 11. Cách đọc cảnh báo và chẩn đoán lịch bị sai

| Hiện tượng trên Planning Board / order | Nguyên nhân cần kiểm | Cách xác minh |
|---|---|---|
| A kết thúc sau 12:00 dù bắt đầu 08:00 | Hệ thống kéo dài hoạt động qua downtime, duration 4h chưa đúng hoặc calendar sai | Xem operation work/duration và resource time buckets |
| B bắt đầu ngay 13:00 | Thiếu setup 1h, setup không được xét hoặc đã đặt sai điều kiện | Xem setup matrix/resource occupancy |
| A và B cùng chạy 08:00–11:00 | Infinite mode hoặc resource capacity sai | Kiểm finite scheduling và capacity = 1 |
| Setup 12:00–13:00 | Chồng downtime, lịch bảo trì không được đưa vào PP/DS | Kiểm non-working interval trên MX-01 |
| A vẫn bị báo trễ trong lịch đúng | Due time/time zone/pegging hoặc order-level finish khác hoạt động | Đối chiếu cùng múi giờ và các operation khác |
| B bị báo trễ 30 phút sau dừng thêm | Downtime 1,5h, capacity thiếu 0,5h | So timeline mới và cảnh báo |
| Lệnh gấp được tự chèn trước A | Fixed flag không được giữ, heuristic đổi priority hoặc constraint không áp | Kiểm order fixing, scheduling strategy và before/after |
| Board hiển thị hai order nhưng thiếu một setup | Setup state ban đầu, sequence rule/matrix không được gọi | Kiểm order sequence, changeover step và log |
| Gantt khớp nhưng sau save khác | Propagation, rescheduling, planning run hoặc cố định chưa đúng | Đọc lại saved operation times và alerts |
| Chỉ thấy due date theo ngày | Thiếu mốc giờ trong yêu cầu, report làm tròn ngày | Truy exact requirement time và timezone |
| Có PM order nhưng machine vẫn available | Thiếu tích hợp/entry downtime trên resource | Xác minh equipment-to-resource assignment và capacity interval |
| Hệ thống đề xuất thêm resource/máy | Mô hình cho phép alternate capacity không được nêu | Kiểm resource selection, qualification và phê duyệt |

**Cách tiếp cận:** ghi lại **triệu chứng → message/alert đầy đủ → dữ liệu master → constraint → lịch thực tế → hành động có phê duyệt**. Không tự sửa due date hoặc xóa downtime để làm thanh Gantt chuyển từ đỏ sang xanh.

## 12. Bộ test nghiệm thu kế hoạch hai lệnh

### 12.1. Ma trận positive, negative và biến thể

| Test ID | Đầu vào/hành động | Kết quả mong đợi |
|---|---|---|
| **CAL-01** | Mở lịch MX-01 ngày 22/06 | 08:00–12:00 và 13:00–17:00 available, 12:00–13:00 blocked |
| **CAP-01** | Xem resource và scheduling mode | Không thể chạy song song, finite constraint được áp |
| **ORD-01** | Kiểm lệnh A | Duration liên tục **4h**, ready 08:00, due 12:00 |
| **ORD-02** | Kiểm lệnh B | Duration liên tục **3h**, ready 08:00, due 17:00 |
| **SET-01** | Chuyển sản phẩm giữa A/B | Setup **1h liên tục** được giữ riêng |
| **POS-01** | Dispatch **A → B** | A08–12, PM12–13, setup13–14, B14–17 |
| **POS-02** | Tính tardiness cả hai | A = 0h, B = 0h |
| **POS-03** | Tính load MX-01 | Processing 7h, setup 1h, net capacity 8h, không overlap |
| **NEG-01** | Dispatch **B → A** | A hoàn tất sớm nhất **17:00**, trễ **5h** |
| **NEG-02** | Cho setup chồng 12:00–13:00 | Bị phát hiện vi phạm downtime |
| **NEG-03** | Cho A chạy 09:00–13:00 | Bị phát hiện vượt hạn/downtime và không liên tục |
| **NEG-04** | Cố gán A và B song song | Bị từ chối hoặc báo capacity overload theo giải pháp |
| **VAR-01** | Dừng thêm 13:00–13:30 | Setup13:30–14:30, B14:30–17:30 nếu có OT, trễ 30 phút |
| **VAR-02** | Dừng thêm, **không** OT | B không thể hoàn tất trong ca 22/06; cần ca tương lai xác minh |
| **URG-01** | Chèn lệnh gấp **60 phút** vào 08:00–12:00 khi A fixed | Không được chèn; A và công suất bảo vệ |
| **URG-02** | Thêm 60 phút vào lịch đầy | Phát hiện tối thiểu **thiếu 1 giờ** công suất, chưa xét setup thêm |
| **SAVE-01** | Save/propagate lịch A → B | Readback start/finish giữ nguyên, không có alert trễ |
| **GOV-01** | Trình lịch và biến thể cho điều độ | Có xác nhận chấp thuận hoặc quyết định điều chỉnh |

**Không tự đánh dấu PASS cho ca âm** chỉ vì phần mềm không cho kéo thanh. Phải xác định **lý do từ chối đúng điều kiện đang kiểm**: ví dụ NEG-04 cần do capacity overload, không phải do user thiếu quyền chỉnh sửa.

### 12.2. Mẫu evidence log

~~~text
Practice context  : nha-may
Lesson            : pp-ds-detailed-scheduling-011
Test / Run ID     : [POS-01 / saved-run-id]
System / Client   : [actual system and client]
Plant / Resource  : NM01 / MX-01
Scheduling date   : 22/06/2026 (Asia/Ho_Chi_Minh)
Order references  : [actual ID for A] / [actual ID for B]
Available slots   : 08:00-12:00 and 13:00-17:00
Downtime          : 12:00-13:00
A                 : 08:00-12:00, due 12:00
Setup A->B        : 13:00-14:00
B                 : 14:00-17:00, due 17:00
Overlap           : NONE
Tardiness         : A=0, B=0
Resource load     : 8h/8h net capacity
Scheduling alerts : [message/alert with severity]
Evidence          : [Planning Board, order operation details, log]
Tester            : [person/role/time]
Reviewer          : [dispatcher/process owner]
Decision          : [PASS/FAIL/BLOCKED + reason]
~~~

Không đưa ảnh chụp thiếu resource, ngày và mốc giờ vào bộ nghiệm thu. Nếu Planning Board có hiển thị theo múi giờ khác, cần **quy đổi rõ và giữ lại timestamp nguồn** trước khi đưa vào bảng.

## 13. Phân biệt thay đổi lịch với kết quả thực hiện sản xuất

Trong bài này, người học mới **lập lịch**; chưa có dữ liệu nào cho thấy A hoặc B được bắt đầu, xác nhận công đoạn, tiêu hao vật tư hay nhập kho. Vì vậy:

- **Scheduled start/finish** là kế hoạch, không phải **actual confirmation**.
- **Sẵn sàng vật tư** là tiền đề giả định, không chứng minh hàng đã được **goods issue**.
- **Máy được bảo trì** theo downtime kế hoạch không chứng minh mọi phiếu PM đã **technically completed**.
- Không được phát sinh **GI 261, GR 101, confirmation, FI journal hay chi phí CO** chỉ từ việc kéo một hoạt động trên PP/DS.
- Khi đi vào sản xuất thực tế, phải đối chiếu lịch với **production order status, actual confirmations, resource utilization và exceptions**. Nếu PP/DS tích hợp PP/MM/EAM/MES, xem đúng log cập nhật và chứng từ nguồn.

Điều này đặc biệt quan trọng trong mô-đun **SAP_FUNCTIONAL**, vốn yêu cầu đối chiếu chuỗi chứng từ. Ở bài lập lịch, **đầu ra được nghiệm thu là lịch khả thi và quyết định điều độ**, chứ không phải một bút toán kế toán tự sinh.

## 14. Quy trình xử lý ngoại lệ và phê duyệt lịch

### 14.1. Nếu lịch không còn đáp ứng cả hai hạn

~~~mermaid
flowchart TD
    A["Nhận yêu cầu lập lịch A/B trên MX-01"] --> B["Khóa resource calendar, downtime, setup và due dates"]
    B --> C["Tính capacity ròng và enumerate hai thứ tự"]
    C --> D{"Có lịch đáp ứng cả hai hạn?"}
    D -- "Có" --> E["Chọn A trước B; lưu/readback và kiểm alerts"]
    E --> F["Điều độ/Process Owner xác nhận lịch"]
    D -- "Không" --> G["Đo chính xác thiếu công suất và đơn hàng bị trễ"]
    G --> H["Đề xuất OT/resource khác hoặc đổi cam kết"]
    H --> I{"Phê duyệt phương án mới?"}
    I -- "Chưa" --> J["Giữ blocker, không tự nới ca hoặc đổi hạn"]
    I -- "Có" --> K["Lập lịch lại, kiểm test và thông báo bên liên quan"]
    K --> F
~~~

### 14.2. Ai phải ký quyết định gì?

| Vai trò | Quyết định/trách nhiệm |
|---|---|
| **Production Planner / Dispatcher** | Chọn thứ tự, đối chiếu finite capacity, duy trì lịch được duyệt |
| **Production Supervisor** | Xác nhận thực thi trên máy, chuyển đổi sản phẩm và khả năng chạy liên tục |
| **Maintenance / EAM Owner** | Xác nhận downtime bảo trì có hiệu lực và nếu thay đổi khoảng dừng |
| **Customer Service / Supply Planning** | Đánh giá tác động hạn giao, thương lượng nếu B trễ |
| **PP/DS Functional Consultant** | Kiểm master/resource, quy tắc scheduling, setup, test evidence và alerts |
| **Process Owner** | Chấp thuận lịch chính hoặc phương án thay đổi/công suất bổ sung |

Nếu ngày 22/06 có dừng thêm 30 phút, **không tự đánh dấu đơn B “on time”** sau khi duyệt overtime. Kết quả 17:30 vẫn trễ so với hạn 17:00 cho tới khi có **cam kết giao mới được chấp thuận**. Cần lưu đủ **trễ 30 phút, quyết định xử lý và người nhận thông báo**.

### 14.3. Hồ sơ quyết định lịch

| Trường | Dữ liệu mẫu |
|---|---|
| Scenario ID | **NM01-MX01-20260622** |
| Context | **nha-may / Lập lịch hữu hạn và bảo trì** |
| Selected sequence | **A → B** |
| Capacity evidence | Shift 9h − PM 1h = net 8h |
| Workload evidence | A 4h + setup 1h + B 3h = 8h |
| Due-date evidence | A finishes 12:00 due12:00; B finishes17:00 due17:00 |
| Rejected alternative | B → A làm A trễ 5h |
| Risk | Không có capacity buffer; downtime tăng sẽ tác động B |
| Maintenance variation | Dừng thêm30 phút → B17:30 nếu có OT |
| Emergency order | 60 phút không thể chèn khi giữ A fixed và tất cả deadline |
| Owner/approver | Điều độ + người chịu trách nhiệm sản xuất |
| Record | Test IDs, screenshots/log và quyết định chốt lịch |

## 15. Bài tập tự luyện: bảo vệ lựa chọn thứ tự lệnh

Sử dụng **đúng dữ kiện nhánh lập lịch của nha-may**, không lấy thêm dữ kiện vật tư, sản xuất theo mẻ, chi phí hoặc bảo trì từ các nhánh độc lập.

**Đề:** Ngày **22/06/2026**, MX-01 làm một ca **08:00–17:00**, không chạy song song, dừng bảo trì **12:00–13:00**. A cần **4h liên tục**, hạn **12:00**; B cần **3h liên tục**, hạn **17:00**. Hai lệnh đều sẵn sàng từ đầu ca. Mỗi lần đổi giữa hai sản phẩm cần **1h liên tục** trên máy. Hệ thống yêu cầu lưu lịch hữu hạn.

1. Tính gross shift, downtime, net capacity, tổng processing, tổng setup và công suất trống.
2. Viết lịch hoàn chỉnh **A → B** theo từng đoạn bắt đầu/kết thúc; tính tardiness của từng lệnh.
3. Viết lịch **B → A** sớm nhất trong ca mà không chồng downtime, không ngắt công đoạn; tính thời gian trễ A.
4. Một planner đề xuất tận dụng **12:00–13:00** để đổi sản phẩm sau A. Đề xuất đó sai ở đâu?
5. Nếu dừng thêm **13:00–13:30**, B có thể kết thúc trước 17:00 không? Nếu duyệt tăng ca 30 phút, B kết thúc lúc nào, trễ hạn bao nhiêu?
6. Nếu không duyệt tăng ca, có được chạy B **14:30–17:00** và nửa giờ còn lại vào ca hôm sau không?
7. Nếu A đã fixed, một lệnh gấp **60 phút** muốn chen vào 08:00–12:00 có phù hợp không? Mức thiếu công suất tối thiểu nếu cộng lệnh đó vào ngày là bao nhiêu?
8. Liệt kê **sáu bằng chứng** cần có khi trình người điều độ phê duyệt lịch.

<details>
<summary>Đáp án tự đối chiếu</summary>

**1.** Gross = 17−08 = **9h**; downtime = **1h**; net = **8h**. Processing = A4+B3 = **7h**, setup **1h**, workload **8h**, công suất trống **0h**. Load ròng **100%**, tỷ phần processing **87,5%**, setup **12,5%**.

**2. Lịch A → B:** A **08:00–12:00**, bảo trì **12:00–13:00**, setup **13:00–14:00**, B **14:00–17:00**. A hoàn tất đúng 12:00, B đúng 17:00, **tardiness A = B = 0**.

**3. Lịch B → A:** B **08:00–11:00**, setup **11:00–12:00**, bảo trì **12:00–13:00**, A **13:00–17:00**. B đạt hạn, nhưng A hoàn tất lúc 17:00 so với hạn 12:00 → **trễ 5 giờ**, không đạt mục tiêu cả hai hạn.

**4.** Khoảng **12:00–13:00** là downtime đã chặn máy, không thể đồng thời sử dụng để setup. Setup cần một giờ máy sẵn sàng, nên phải đặt **13:00–14:00** sau A.

**5.** Downtime tăng thành **12:00–13:30**. Setup **13:30–14:30**, B **14:30–17:30** nếu overtime được duyệt; B **trễ 30 phút** so với hạn 17:00. Không có lịch trong ca 08:00–17:00 đáp ứng đầy đủ hai hạn với điều kiện mới.

**6. Không.** B phải chạy **3 giờ liên tục**, nên không được chia 2,5 giờ ngày 22/06 và 0,5 giờ ở ca khác. Khi không có OT, phải chờ **một khoảng đủ 3 giờ liên tục** ở ca được xác nhận và thông báo lịch/hạn mới; đề không cung cấp giờ ca sau.

**7. Không.** A đã fixed toàn bộ **08:00–12:00**, các khoảng còn lại đã dành cho bảo trì, setup và B. Tổng workload sau khi thêm 60 phút tối thiểu **9h** so với net **8h**, thiếu ít nhất **1 giờ** chưa tính setup phát sinh của lệnh gấp; phải xin thêm năng lực hoặc đổi cam kết.

**8.** Ví dụ: (i) resource/calendar MX-01 ngày 22/06; (ii) downtime 12–13 có hiệu lực; (iii) order/operation A 4h, ready08, due12; (iv) B 3h, ready08, due17; (v) setup matrix/operation xác nhận 1h liên tục; (vi) Planning Board readback lịch A08–12/setup13–14/B14–17; bổ sung **finite constraint, alert/tardiness report, lịch B-first bị từ chối, user/time và sign-off của điều độ**.

</details>

## 16. Checklist nghiệm thu bài PP/DS

| Điều kiện | Kết quả cần xác nhận |
|---|---|
| Đúng dữ kiện tình huống | NM01, 22/06/2026, MX-01, A/B, giờ Việt Nam |
| Resource finite | Không chạy song song; capacity dùng đúng một máy |
| Calendar chính xác | Working 08–12 và 13–17, downtime 12–13 |
| Durations đúng | A = 4h liên tục, B = 3h liên tục |
| Setup đúng | 1h liên tục, không chồng downtime |
| Hạn chính xác | A 12:00, B 17:00 |
| Lịch chấp nhận | A 08–12; setup 13–14; B 14–17 |
| Kết quả hạn | A và B đều tardiness 0 |
| Lịch đảo đã thử | B-first khiến A trễ 5h |
| Capacity check | Net 8h = A4h + setup1h + B3h |
| Dừng thêm 30 phút | B sớm nhất 17:30 nếu OT, báo trễ 30 phút |
| Không có OT | Không ngắt B để nối ca tùy tiện |
| Lệnh gấp 60 phút | Không chèn khi A fixed, thiếu tối thiểu 1h |
| Save/readback | Lịch lưu đúng operation times, không alert quá tải/trễ |
| Traceability | Có order references, setup, downtime, logs/test IDs |
| Governance | Người điều độ/chủ quy trình xác nhận và quản lý ngoại lệ |

## 17. Ghi nhớ và tài liệu tham khảo

**Quy tắc quyết định của bài:** A phải chiếm **08:00–12:00** để giữ hạn sớm nhất; sau dừng bảo trì **12:00–13:00**, cần đúng **1 giờ setup 13:00–14:00**, rồi B chạy **14:00–17:00**. Tổng năng lực máy được dùng hết, **không có khoảng trống**. Đảo B lên đầu làm A trễ **5 giờ**; thêm downtime **30 phút** làm B sớm nhất **17:30** nếu có tăng ca; lệnh gấp **60 phút** không thể chen vào A đã cố định. Đây là kết luận **theo dữ liệu bài tập**, cần được kiểm trong công cụ PP/DS với resource calendar, finite scheduling, setup, operation dates và due-date alerts.

Để đọc sâu trên **SAP Help Portal** (https://help.sap.com), tra theo đúng release các chủ đề: *Production Planning and Detailed Scheduling (PP/DS)*, *Finite Scheduling*, *Detailed Scheduling Planning Board*, *Resources and Capacity*, *Production Data Structures*, *Setup Activities and Setup Matrix*, *Scheduling Heuristics and Optimization*, *Order Pegging and Dates*, *Capacity Scheduling*, *Maintenance Downtime Integration* và *Scheduling Alerts*. Khi dùng S/4HANA embedded PP/DS, SAP APO hoặc môi trường tích hợp EAM/MES, kiểm tài liệu đúng giải pháp và quyền vận hành thực tế; không xem sơ đồ dạy học là chứng cứ lịch đã được post hoặc release trên production.
