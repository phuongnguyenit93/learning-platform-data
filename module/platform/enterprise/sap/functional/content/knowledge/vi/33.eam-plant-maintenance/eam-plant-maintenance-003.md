# Cấu hình task list, maintenance plan, chu kỳ hoặc counter rồi kiểm tra thời điểm sinh công việc

## Mục tiêu và phạm vi

Trong SAP Functional, một kế hoạch bảo trì chỉ có giá trị khi có thể giải thích được **việc gì phải làm, trên thiết bị nào, vì sao đến hạn và chứng từ nào đã được sinh**. Bài này thuộc chương Quản lý bảo trì SAP EAM/PM, tập trung vào cấu hình nền, dữ liệu chủ và kiểm thử lịch bảo trì. Không thực hiện thao tác trên hệ thống SAP thật.

Sau bài học, người học có thể:

- Chuẩn bị task list và chọn kế hoạch theo thời gian hoặc theo mức sử dụng.
- Liên kết thiết bị, maintenance item, task list và counter đúng phạm vi.
- Tách ngày dự kiến bảo trì, thời điểm gọi việc, giờ đo, giờ nhập số đo và giờ chạy kiểm tra.
- Truy từ một lần gọi kế hoạch đến thông báo/lệnh, đối chiếu dữ liệu đã dùng và nhận ra công việc bị tạo sớm, tạo thiếu hoặc tạo trùng.

Ví dụ chính dùng nhánh bảo trì của **NM-06**, nhà máy **NM01**, tháng **06/2026**, giờ Việt Nam. Các nhánh sản xuất, phối trộn và thu hồi không được cộng vào bài này. Mã kỹ thuật dưới đây là định danh học tập; khi hệ thống tự đánh số, lưu bảng ánh xạ giữa mã bài và số chứng từ thật trong môi trường thử.

## 1. Xác định đúng vai trò của từng đối tượng

| Đối tượng | Câu hỏi cần trả lời trong hồ sơ kiểm thử |
|---|---|
| Equipment / functional location | Bảo trì thiết bị EQ-01 tại FL-01 hay nhầm một đối tượng khác? |
| Task list | Những bước chuẩn nào, vật tư và nguồn lực nào sẽ được đưa vào công việc? |
| Maintenance item | Phạm vi công việc của đối tượng nào trong kế hoạch? |
| Maintenance plan | Quy tắc lặp và tham số gọi việc nào được sử dụng? |
| Counter và measurement document | Đồng hồ nào, đơn vị gì, số tích lũy đã được ghi nhận là bao nhiêu? |
| Maintenance call | Lần đến hạn nào trong lịch đang được xử lý? |
| Call object | Kết quả là thông báo hay lệnh, và số chứng từ liên quan là gì? |

Task list có thể được gắn với maintenance item để mô tả bước làm, phụ tùng và thời gian. Loại kế hoạch và thao tác lập lịch quyết định cách sinh call object, không phải chỉ việc lưu task list. Xem [SAP Help: Manage Maintenance Plans](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e72f747389b340229f7fa343975bfa57/f0e9632b0e654fbeae597bad6abb823c.html).

Sơ đồ kiểm soát cho bài thực hành:

```text
EQ-01 tại FL-01
  ├─ Counter giờ chạy → Measurement documents
  └─ Maintenance item ← Task list phù hợp
                   ↓
              Maintenance plan
                   ↓ lập lịch / kiểm tra đến hạn
              Maintenance call
                   ↓ theo category đã chọn
       Thông báo BT-22 → Lệnh PM-22
                   ↓
       Thực hiện → Hoàn tất → Đối chiếu chi phí
```

Trong luồng này, **BT-22 là thông báo, PM-22 là lệnh**. Không gọi hai chứng từ này là hai lần bảo trì độc lập.

## 2. Tách Customizing khỏi dữ liệu chủ

Không gọi mọi thao tác nhập liệu là “cấu hình”. Trước khi thử, lập bảng quyết định:

| Lớp | Cần xác lập | Bằng chứng cần giữ |
|---|---|---|
| Customizing | Maintenance plan category, đối tượng được gọi, dải số; loại lệnh nếu dùng luồng sinh lệnh | Giá trị cấu hình có hiệu lực trong client thử |
| Dữ liệu chủ | Thiết bị, vị trí, work center, task list, counter, maintenance item và plan | Số đối tượng, trạng thái, phiên bản/ngày hiệu lực |
| Dữ liệu giao dịch | Chứng từ đo, lần lập lịch, call, thông báo, lệnh | Mã tham chiếu và thời điểm ghi nhận |
| Vận hành lịch | Ai/chương trình nào chạy, phạm vi chọn, lần chạy và lỗi | Nhật ký chạy và danh sách kết quả |

Maintenance plan category xác định call object. Nếu dùng category sinh lệnh, cấu hình loại lệnh có thể cho phép release ngay; **được tạo** và **được release** là hai kết quả phải kiểm tra riêng. Không đổi cấu hình dùng chung chỉ để làm một ca thử thành công. Tham khảo [SAP Learning: Customizing Maintenance Plans](https://learning.sap.com/courses/exploring-preventive-maintenance-in-sap-s-4hana-asset-management/customizing-maintenance-plans_fd8a0b58-9e0b-4364-93a3-020a45892687).

**Quyết định của bài:** ưu tiên luồng kế hoạch sinh thông báo, sau đó lập PM-22 từ BT-22. Nếu môi trường chỉ triển khai luồng kế hoạch sinh trực tiếp lệnh, thử trên bản sao độc lập, ghi rõ khác biệt và không tạo thêm một lệnh cho cùng việc đã có PM-22. Không giả định mọi category đều có cùng trường hoặc cùng cơ chế chuyển task list.

Tên ứng dụng, quyền và màn hình khác nhau theo phiên bản SAP. Chọn chức năng tạo/đổi task list, tạo/đổi maintenance plan, ghi measurement document và lập lịch mà môi trường được cấp hỗ trợ; không coi một mã giao dịch hay một đường dẫn Fiori là điều kiện duy nhất của bài.

## 3. Chuẩn bị task list có thể kiểm chứng

### 3.1. Chọn loại và thông tin điều khiển

SAP phân biệt task list cho **equipment**, cho **functional location** và **general maintenance task list**. Chọn theo phạm vi tái sử dụng, không chọn chỉ vì tên dễ nhớ. Header cần nhất quán về plant, work center, planner group, trạng thái và strategy nếu có. Control key chi phối cách xử lý công đoạn, gồm nội bộ/thuê ngoài và các chức năng như lập lịch, tính chi phí, xác nhận. Xem [SAP Learning: Managing Task Lists](https://learning.sap.com/courses/exploring-preventive-maintenance-in-sap-s-4hana-asset-management/managing-task-lists_c1dd47a7-7b09-4f36-bfc1-e19b23320dd8).

Với EQ-01, người học chọn equipment task list nếu nội dung chỉ phù hợp thiết bị này; chọn general task list nếu đã có mẫu được duyệt cho nhiều thiết bị tương đương. Ghi lại **loại, group và group counter**. Group counter của task list là thành phần định danh task list, **không phải đồng hồ giờ chạy của thiết bị**.

### 3.2. Thiết kế nội dung cho nhánh NM-06

Dữ liệu bài cho biết PM-22 có **1,5 giờ công nội bộ**, gồm **30 phút chuẩn bị ngoài giờ dừng máy**. Có thể mô hình hóa mẫu công việc như sau; đây là thiết kế kiểm thử, không thay thế quy trình kỹ thuật/an toàn của nhà máy:

| Phần việc | Công nội bộ mẫu | Yêu cầu đối chiếu |
|---|---:|---|
| Chuẩn bị trước cửa sổ dừng | 0,5 giờ | Thực hiện ngoài 12:00–13:00; không chiếm thêm thời gian dừng máy |
| Công việc trong cửa sổ dừng | 1,0 giờ | Nằm trong 12:00–13:00 ngày 22/06 |
| Tổng | 1,5 giờ | Khớp cơ sở tính công, không biến thành 1,5 giờ ngừng sản xuất |

Thời lượng lịch còn phụ thuộc cách tổ chức nhân lực. Trong mẫu trên giả sử một người thực hiện tuần tự phần công nội bộ. Không lấy tổng giờ công làm thời lượng dừng máy một cách tự động.

Trên task list và lệnh mẫu, kiểm tra thêm:

1. Công đoạn được chuyển đúng một lần, đúng thứ tự và đúng nguồn lực.
2. Vật tư dự kiến phù hợp việc đặt trước **2 phụ tùng**; lượng thực dùng phải đối chiếu xuất/trả sau này.
3. Dịch vụ ngoài được phân biệt với công nội bộ; không gộp dịch vụ thành giờ công.
4. Task list factor không bị nhân nhầm làm tăng thời gian hoặc lượng vật tư.
5. Thay đổi task list sau khi đã sinh chứng từ phải có bằng chứng kiểm tra lại lệnh; không mặc nhiên coi lệnh cũ đã được cập nhật.

Khi gắn task list vào maintenance item, phải kiểm tra trạng thái cho phép sử dụng. Với strategy plan, strategy trên task list và maintenance item phải khớp; các package gắn vào công đoạn xác định tần suất thực hiện. Xem [SAP Help: Assignment of Task Lists to a Maintenance Item](https://help.sap.com/docs/SAP_ERP/11825b10747e4ee4b91ecc1dba612536/d31ac253d0a4b54ce10000000a174cb4.html).

Nếu category thông báo không hỗ trợ chuyển đầy đủ task list theo luồng đang dùng, ghi rõ task list sẽ được chọn/khai triển ở bước tạo PM-22. Bằng chứng cuối cùng phải là nội dung trên **lệnh**, không chỉ là task list đã tồn tại.

## 4. Chọn quy tắc bảo trì

### 4.1. Một chu kỳ hay nhiều gói việc?

| Nhu cầu | Thiết kế khởi đầu |
|---|---|
| Một việc lặp sau một khoảng thời gian | Single cycle plan theo thời gian |
| Một việc lặp theo giờ chạy/sản lượng | Single cycle plan theo performance |
| Nhiều gói kiểm tra/thay thế có tần suất khác nhau | Strategy plan và package |
| Nhiều counter hoặc nhiều điều kiện khác chiều đo | Phân tích riêng khả năng multiple counter plan và cách kết hợp điều kiện |

Single cycle plan không cần strategy; strategy plan sử dụng strategy chứa package và quy tắc lập lịch. Không dựng strategy nhiều package nếu yêu cầu chỉ có một chu kỳ đơn giản. Xem [SAP Help: Maintenance Strategy](https://help.sap.com/docs/SAP_ERP_SPV/11825b10747e4ee4b91ecc1dba612536/8a99c2537d3ab74ce10000000a174cb4.html).

Trong bài chính chỉ có một mốc giờ chạy cần xét. Chưa có dữ kiện để tự bổ sung điều kiện “hoặc sau sáu tháng”, một counter thứ hai, hay một lần bảo dưỡng khác.

### 4.2. Nếu dùng strategy

Đối với ví dụ mở rộng độc lập, có thể xây gói kiểm tra mỗi 500 giờ và gói bảo dưỡng mỗi 2.000 giờ. Phải xác định khi hai gói cùng đến hạn thì chạy cả hai hay gói lớn thay gói nhỏ. Hierarchy của package điều khiển việc đó; đồng thời phải đối chiếu công đoạn thực tế trên call object. Đây là ví dụ thiết kế thêm, không phải dữ liệu của EQ-01. Tham khảo [SAP Learning: Describing a Maintenance Strategy](https://learning.sap.com/courses/exploring-preventive-maintenance-in-sap-s-4hana-asset-management/describing-a-maintenance-strategy_b2900f3e-c7f6-4b5a-89f5-05baf211a581).

## 5. Cấu hình counter và dữ liệu đo

Counter là dạng measuring point gắn với đối tượng kỹ thuật, có characteristic và đơn vị tương ứng. Estimated annual performance là dữ liệu dùng cho tính lịch. Cần measurement document ban đầu để khởi động kế hoạch sử dụng counter. Xem [SAP Learning: Creating and Maintaining a Counter for a Technical Object](https://learning.sap.com/courses/exploring-preventive-maintenance-in-sap-s-4hana-asset-management/creating-and-maintaining-a-counter-for-a-technical-object_de3287f2-aab5-4e90-8a24-2e7470aab874).

Với EQ-01, lập phiếu kiểm dữ liệu:

| Thuộc tính | Giá trị/điều kiện của bài |
|---|---|
| Đối tượng | EQ-01, vị trí FL-01 |
| Đại lượng | Giờ vận hành tích lũy |
| Mốc bảo dưỡng đang xét | 2.000 giờ |
| Số đo trước đã có trong hệ thống | 1.995 giờ |
| Số đo thực tiếp theo | 2.001 giờ |
| Thời điểm đo thực | 16:00 ngày 21/06/2026 |
| Thời điểm ghi vào hệ thống | 08:00 ngày 22/06/2026 |
| Lượt kiểm tra sau khi nhập bù | 08:15 ngày 22/06/2026 |
| Múi giờ trình bày | Việt Nam, UTC+7 |

**2.000 giờ là mốc tích lũy sắp tới**, không phải tự động là “cộng 2.000 vào 1.995”. Chênh lệch giữa hai số đo là 6 giờ; không nhập 6 thay cho tổng số đo 2.001 nếu trường đang yêu cầu total counter reading.

Nếu tạo bản sao single cycle để minh họa chu kỳ 2.000 giờ từ mốc gốc 0, ghi rõ mốc gốc này là **tham số lịch của bản sao**, không đặt lại đồng hồ thật của EQ-01 về 0. Khi nối tiếp kế hoạch đã chạy, phải dùng lịch sử/mốc bắt đầu đã xác minh; không restart tùy ý để ép ngày đến hạn.

Không tự bịa estimated annual performance hay ngày bắt đầu lịch từ các số 1.995 và 2.001. Hai số này đủ để kiểm tra vượt mốc, nhưng chưa đủ để tính duy nhất ngày dự báo của SAP. Trong hồ sơ thử, ghi riêng giá trị annual performance và dữ liệu khởi tạo thực sự đang dùng. Nếu chưa có, kết luận giới hạn ở kiểm tra dữ liệu đo và điều kiện nghiệp vụ, chưa kết luận chính xác ngày gọi theo thuật toán lịch.

## 6. Hiểu đúng thời điểm sinh công việc

### 6.1. Ba lớp thời gian của kế hoạch

- **Planned date:** ngày dự kiến cần bảo trì.
- **Call date:** ngày dự kiến tạo call object; có thể sớm hơn planned date để chuẩn bị nguồn lực.
- **Thời điểm tạo thực tế:** thời điểm lần lập lịch/giám sát xử lý thành công và lưu chứng từ.

Call horizon chỉ xác định điều kiện gọi, không thay cho việc lập lịch. Scheduling period xác định khoảng tính các kỳ tương lai, không phải chu kỳ chạy job. Xem [SAP Learning: Scheduling a Single Cycle Plan](https://learning.sap.com/courses/exploring-preventive-maintenance-in-sap-s-4hana-asset-management/scheduling-a-single-cycle-plan_a3991299-f39a-4a0f-8664-5909da45e4d6).

Ví dụ số học **độc lập với NM-06**: dùng chu kỳ 30 ngày lịch, bắt đầu 01/06/2026, không có dịch lịch hay điều chỉnh hoàn tất:

```text
Ngày dự kiến đầu tiên = 01/06 + 30 ngày = 01/07/2026
Call horizon 80%      = sau 24 ngày    = 25/06/2026
Call horizon 100%     = sau 30 ngày    = 01/07/2026
```

80% nghĩa là đã đi qua 80% chu kỳ, không phải tạo trước 80% chu kỳ. Nếu job chỉ xử lý sau ngày 25/06, không được ghi ngày 25/06 là giờ tạo thực tế của chứng từ mà không kiểm tra nhật ký.

### 6.2. Counter không mặc nhiên là cơ chế báo động thời gian thực

SAP tính ngày dự kiến của performance-based plan dựa trên dữ liệu counter và estimated annual performance. Các số đo mới là cơ sở cập nhật lại lịch; call horizon là một tham số trong quá trình đó. Xem [SAP Learning: Scheduling a Performance-Based Maintenance Strategy Plan](https://learning.sap.com/courses/exploring-preventive-maintenance-in-sap-s-4hana-asset-management/scheduling-a-performance-based-maintenance-strategy-plan_f24f6060-9aa8-4fed-b509-aa1eeca6acdf).

Vì vậy cần tách:

1. **Kết luận từ số đo đã ghi:** 1.995 chưa tới mốc 2.000, còn 2.001 đã vượt mốc 1 giờ.
2. **Kết quả của thuật toán lịch:** có thể tạo call object theo dự báo và tham số trước khi số đo thực chạm ngưỡng.
3. **Quy tắc nghiệp vụ chỉ cho gọi theo số đo thực:** nếu yêu cầu này là bắt buộc, phải thiết kế và kiểm thử cơ chế kiểm soát được môi trường hỗ trợ. Không tự gọi một checkbox giả định là tính năng chuẩn.

SAP lưu ý phải cập nhật số đo thường xuyên, kể cả khi không thay đổi; nếu không, kế hoạch có thể tiếp tục gọi việc theo mức sử dụng ước tính. **Call horizon 100% không tự biến kế hoạch thành bộ kích hoạt tức thời theo số đo thực.** Xem [SAP Help: Performance-Based Maintenance Plan](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f7d969cde600466b96094e772632c3f3/bfa7ce5314894208e10000000a174cb4.html?q=Scoping+Order).

### 6.3. Các yếu tố phải ghi trước khi so kết quả

Giữ ảnh/chụp dữ liệu hoặc bản xuất của:

- Cycle, đơn vị, mốc khởi tạo và counter được gán.
- Call horizon kèm đơn vị; scheduling period.
- Quy tắc lịch ngày, factory calendar nếu dùng.
- Shift factors, tolerance, cycle modification factor nếu có.
- Completion requirement và tình trạng lần gọi trước.
- Trạng thái active/inactive, phạm vi chọn của lần lập lịch và nhật ký xử lý.

Đây là checklist điều tra, không phải chỉ dẫn nhập một bộ giá trị mặc định cho mọi hệ thống. Cách gọi chuẩn cần được kiểm tra qua lần lập lịch và deadline monitoring: khi đủ điều kiện, hệ thống chuyển maintenance call thành call object. Tham khảo [SAP Help: Scheduling and Automatic Scheduling](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/efc7922405fd4d56b7571930c5eaa798/2d396b50389ff015e10000000a44176d.html?locale=en-US&state=PRODUCTION&version=2023.latest).

## 7. Bài thực hành NM-06: đề bài

### 7.1. Dữ kiện cần dùng

Nhà máy NM01 có thiết bị **EQ-01** ở **FL-01**, mốc bảo dưỡng **2.000 giờ**, số đo trước **1.995**. Số đo **2.001** được đo lúc **16:00 ngày 21/06**, nhưng tới **08:00 ngày 22/06** mới nhập vào hệ thống. Lượt kiểm tra cuối ngày 21/06 chỉ thấy 1.995; lượt 08:15 ngày 22/06 thấy số đo đã đến hạn.

Máy **MX-01** có ca **08:00–17:00 ngày 22/06**, không chạy song song. Khoảng dừng bảo trì đã được duyệt là **12:00–13:00**. Lịch liên quan:

- Lệnh A: 08:00–12:00.
- Bảo trì: 12:00–13:00.
- Đổi sản phẩm: 13:00–14:00.
- Lệnh B: 14:00–17:00.

Từ thông báo **BT-22**, lệnh **PM-22** đặt trước và xuất 2 phụ tùng, mỗi chiếc **150.000 đồng**, sau đó trả 1. Công nội bộ **1,5 giờ × 200.000 đồng**, gồm 30 phút chuẩn bị ngoài giờ dừng. Dịch vụ **250.000 đồng** được xác nhận sau hoàn tất kỹ thuật, trước đóng nghiệp vụ. Đối tượng nhận quyết toán là **CC-01**. Bỏ qua thuế; không cộng khoản bảo trì vào lệnh sản xuất đã chốt giá thành.

### 7.2. Yêu cầu thực hiện trong môi trường thử

1. Chọn loại task list, kiểm tra dữ liệu điều khiển và chuẩn bị mẫu việc cho EQ-01.
2. Chọn maintenance plan theo performance; ghi rõ category và call object. Với một chu kỳ đơn, giải thích vì sao không bắt buộc phải có strategy.
3. Gắn đúng counter giờ chạy; ghi tham số lịch, mốc khởi tạo và annual performance thực sự dùng. Không dùng mã MX-01 thay EQ-01 nếu chưa có ánh xạ đối tượng được duyệt.
4. Lưu trạng thái trước khi nhập bù, gồm measurement document cuối cùng và dữ liệu mà lượt kiểm tra cuối 21/06 nhìn thấy.
5. Ghi nhận số đo với **thời điểm đo 16:00 ngày 21/06**, đồng thời bảo toàn dấu vết **thời điểm nhập 08:00 ngày 22/06**.
6. Tại lượt 08:15 ngày 22/06, kiểm tra lại điều kiện; lưu lịch trước/sau, call number, trạng thái, planned date, call date và thời điểm tạo thực tế nếu đã có.
7. Truy BT-22 và PM-22 theo luồng category đã chọn. Nếu BT-22/PM-22 đã tồn tại cho cùng việc, đối chiếu và tái sử dụng theo quy trình, không tạo thêm một cặp chứng từ.
8. Kiểm tra task list thực sự được chọn/khai triển trên PM-22. Xác nhận 30 phút chuẩn bị không kéo dài khoảng dừng máy quá 13:00.
9. Chạy lại kiểm tra cho cùng lần gọi, không dùng manual call hoặc restart. Chứng minh không sinh thêm công việc cho cùng call.
10. Lập kết luận ngắn: điều kiện dựa số đo được phát hiện lúc nào, SAP đã tạo chứng từ lúc nào, có khác nhau không và vì sao.

Nếu không có chức năng mô phỏng lịch theo thời điểm quá khứ, dùng các bản chụp trạng thái/bản sao độc lập. Không đổi đồng hồ hệ thống sản xuất hoặc sửa lùi audit timestamp để dựng kết quả.

## 8. Tự đối chiếu: kết quả và cách giải thích

### 8.1. Dòng thời gian đúng

| Mốc | Dữ liệu có thể chứng minh | Kết luận |
|---|---|---|
| Cuối 21/06 | ERP mới có tổng 1.995 giờ | Chưa đủ bằng chứng trong ERP để kết luận đã vượt 2.000 theo số đo thực |
| 16:00 ngày 21/06, nhìn lại sau khi nhập bù | Thời điểm vật lý đo được 2.001 | Thiết bị đã vượt mốc ở thời điểm đo; dữ liệu này khi đó chưa được nhập |
| 08:00 ngày 22/06 | Số đo 2.001 được ghi vào ERP | Từ đây dữ liệu mới có thể được lượt kiểm tra sau sử dụng |
| 08:15 ngày 22/06 | Lượt kiểm tra thấy 2.001 | Điều kiện nghiệp vụ theo số đo thực đã đến hạn, vượt 1 giờ |
| 12:00–13:00 ngày 22/06 | Khoảng dừng được duyệt | Bố trí bảo trì trong cửa sổ này, không chiếm giờ của A hoặc B |

Không ghi “ERP đã tự tạo lệnh lúc 16:00 ngày 21/06” chỉ vì measurement document mang thời điểm đo đó. Cũng không khẳng định mọi cấu hình SAP sẽ tự tạo BT-22 đúng 08:15. Thời điểm tạo phải lấy từ call history/chứng từ/nhật ký lần chạy.

Nếu hệ thống đã tạo thông báo sớm hơn theo dự báo, ghi **kết quả quan sát đó**, đối chiếu annual performance, horizon và dữ liệu đo của lần chạy. Không diễn giải thành hệ thống đã biết số 2.001 trước lúc nhập bù. Nếu yêu cầu nghiệm thu là chỉ sinh theo số đo thực, kết quả tạo sớm chưa đáp ứng yêu cầu dù phù hợp lịch dự báo.

### 8.2. Đúng hạn bảo trì chưa đồng nghĩa đủ công suất

Lịch mẫu không còn chỗ trống trong ca. Công bảo trì 1,5 giờ vẫn có thể gồm 0,5 giờ chuẩn bị ngoài khoảng dừng và 1 giờ trong khoảng dừng. Không kéo dài bảo trì đến 13:30 mà vẫn giữ nguyên B kết thúc 17:00.

Nếu dừng thêm 30 phút sau 13:00, đổi sản phẩm và B phải dịch tương ứng; B kết thúc sớm nhất **17:30 nếu tăng ca được duyệt**. Không được duyệt thì chuyển B sang ca khả dụng tiếp theo và báo lại ngày giao. Việc maintenance plan đã sinh chứng từ không tự chứng minh lịch sản xuất hữu hạn còn khả thi.

### 8.3. Ranh giới đối chiếu chi phí

Đây là kiểm tra phụ để bảo đảm task list và chứng từ phát sinh không bị nhân đôi:

```text
Vật tư ròng  = (2 xuất − 1 trả) × 150.000 = 150.000 đồng
Công nội bộ  = 1,5 × 200.000              = 300.000 đồng
Dịch vụ      =                              250.000 đồng
Tổng PM-22   =                              700.000 đồng
Đối tượng nhận quyết toán: CC-01
```

Đặt trước 2 phụ tùng không đồng nghĩa đã tiêu hao cả 2. Nếu đã ghi chi phí dịch vụ khi nghiệm thu thì hóa đơn khớp không làm tăng chi phí thêm 250.000. Không đưa 700.000 vào MO-06 hoặc một lệnh sản xuất khác đã chốt giá thành. Kiểm tra này không thay thế bài thực hành quyết toán PM chi tiết.

## 9. Ma trận kiểm thử tối thiểu

Khôi phục trạng thái nền hoặc dùng bản sao trước mỗi ca làm thay đổi dữ liệu. Các ca thêm dưới đây là thiết kế thử, không cộng dồn vào PM-22.

| Ca | Thao tác/điều kiện | Tiêu chí kiểm chứng |
|---|---|---|
| K1: task list | Chọn đúng đối tượng, ngày hiệu lực, trạng thái và định danh | Công đoạn trên lệnh đúng mẫu, không bị nhân bởi factor sai |
| K2: strategy không khớp | Thử task list khác strategy với strategy plan trên bản sao | Không nghiệm thu cấu hình này; ghi phản hồi hệ thống và sửa liên kết |
| K3: chỉ lưu plan | Chưa khởi động/chưa chạy lập lịch | Không dùng việc lưu plan làm bằng chứng đã sinh công việc |
| K4: thời gian 30 ngày | Dùng ví dụ độc lập ở mục 6.1 | Phân biệt dự kiến 01/07, gọi 25/06 với thời điểm job thực sự tạo |
| K5: trước nhập bù | Khôi phục snapshot cuối 21/06 | Điều kiện theo số đo thực dùng 1.995; kết quả dự báo ghi riêng |
| K6: sau nhập bù | Lượt 08:15 đọc 2.001 | Nhận ra vượt mốc; truy được dữ liệu nguồn của lần kiểm tra |
| K7: sai đơn vị/giá trị | Thử nhập nhầm số gia tăng thay tổng số đo trên bản sao | Phát hiện trước nghiệm thu; không sửa bằng cách thay mốc lịch tùy ý |
| K8: chạy lại | Xử lý lại cùng plan/call đã có object | Không có thêm object trùng phạm vi; truy được liên kết cũ |
| K9: công việc chưa hoàn tất | Bật completion requirement trên bản sao có kỳ trước đang mở | Kiểm tra tác động lên việc tạo kỳ tiếp theo, không coi là lỗi thiếu job ngay |
| K10: tích hợp sản xuất | So lịch PM-22 với A, đổi sản phẩm và B | Bảo toàn khoảng dừng 12:00–13:00, không chồng máy |

Với K9, đối chiếu định nghĩa hoàn tất của call object và ngày hoàn tất được dùng cho maintenance plan; không chỉ nhìn một dòng xác nhận công. Completion requirement và shift factor là các tham số lịch cần được thử riêng, không thay đồng thời nhiều tham số rồi suy nguyên nhân.

## 10. Hồ sơ nghiệm thu và chẩn đoán nhanh

Mỗi lần thử nên có một dòng hồ sơ:

```text
Plan / item / task list type-group-counter:
Equipment / functional location / operating-hours counter:
Plan category / call object type:
Cycle / unit / cycle-start reference:
Annual performance / horizon / scheduling period:
Measurement document / measured-at / entered-at:
Run ID hoặc nhật ký / checked-at / phạm vi chọn:
Call number / planned date / call date / call status:
Notification / order / created-at:
Kỳ vọng / kết quả quan sát / giải thích khác biệt:
```

| Hiện tượng | Điểm kiểm tra trước |
|---|---|
| Không có công việc mới | Plan đã được lập lịch chưa, active không, horizon đã đạt chưa, kỳ trước đã hoàn tất chưa, lần chạy có chọn plan và có lỗi không |
| Công việc có sớm khi số đo chưa tới mốc | Dự báo annual performance, số đo cũ, call horizon và tham số thực tế |
| Số đo nhập rồi nhưng lịch chưa như dự kiến | Đúng counter/đơn vị chưa, chứng từ đã lưu chưa, lần cập nhật lịch đã xử lý dữ liệu mới chưa |
| Lệnh thiếu bước hoặc sai lượng | Task list nào được chọn, ngày hiệu lực, package, trạng thái, factor và dữ liệu trên lệnh |
| Có hai công việc giống nhau | Plan trùng, nhiều item trùng phạm vi, manual call, restart hoặc hai luồng tạo chứng từ khác nhau |
| Bảo trì làm trễ sản xuất | Quan hệ thiết bị–nguồn lực, cửa sổ dừng, thời gian chuẩn bị và công suất sau bảo trì |

**Điều kiện hoàn thành bài:** có thể truy từ số đo 2.001 của EQ-01 đến lần kiểm tra 08:15, giải thích đúng lịch/call object đã quan sát, chứng minh PM-22 chỉ đại diện một công việc và bảo toàn cửa sổ dừng cùng ranh giới chi phí. Chỉ ảnh màn hình “plan đã lưu” hoặc “lệnh đã có” chưa đủ.
