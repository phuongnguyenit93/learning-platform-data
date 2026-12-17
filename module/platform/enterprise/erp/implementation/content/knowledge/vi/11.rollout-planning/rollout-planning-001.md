# So sánh big bang, pilot, triển khai theo giai đoạn và theo đơn vị

## 1. Lựa chọn lộ trình rollout là lựa chọn cách kiểm soát rủi ro

Triển khai ERP không chỉ là cài đặt hệ thống và chọn một ngày go-live. Doanh nghiệp phải quyết định **phạm vi nghiệp vụ, đơn vị tổ chức, dữ liệu và người dùng nào sẽ chuyển sang hệ thống mới ở mỗi thời điểm**, hệ thống cũ còn hoạt động ở đâu và làm thế nào để các giao dịch liên phòng ban không bị đứt gãy.

Trong phạm vi dịch vụ **ERP_IMPLEMENTATION**, quyết định rollout liên kết trực tiếp với lựa chọn giải pháp, khảo sát chênh lệch (*fit-gap*), thiết kế tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, cutover, nghiệm thu và hỗ trợ vận hành. Một ERP có chức năng phù hợp vẫn có thể tạo gián đoạn lớn nếu chuyển đổi cùng lúc khi dữ liệu chưa sạch hoặc đội hỗ trợ chưa sẵn sàng.

Bốn cách triển khai thường được nhắc đến là:

1. **Big bang:** chuyển toàn bộ phạm vi đã chọn tại một mốc go-live chung.
2. **Pilot:** cho một phạm vi thực tế đại diện vận hành trước, đo kết quả và quyết định mở rộng.
3. **Theo giai đoạn (phân kỳ chức năng/quy trình):** đưa các phân hệ hoặc nhóm quy trình vào sử dụng theo thứ tự phụ thuộc.
4. **Theo đơn vị:** chuyển lần lượt các pháp nhân, chi nhánh, nhà máy, kho, khu vực hoặc nhóm tổ chức.

Đây không phải bốn nhãn loại trừ hoàn toàn. **Pilot mô tả mục tiêu học và xác nhận trước khi nhân rộng**; **theo đơn vị** mô tả trục chia phạm vi. Một pilot tại một chi nhánh có thể chính là **đợt đầu của rollout theo đơn vị**, nhưng chỉ thực sự là pilot nếu có giả thuyết, KPI, tiêu chí thoát và quyết định cải tiến/nhân rộng. Một chương trình có thể dùng **pilot một đơn vị → rollout các đơn vị còn lại**, hoặc **pilot quy trình → triển khai chức năng theo giai đoạn**.

### Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt bản chất, lợi ích và giới hạn của bốn chiến lược rollout.
- Chọn trục phân kỳ phù hợp với phụ thuộc quy trình, pháp nhân, kho, dữ liệu và tích hợp.
- Xây ma trận đánh giá và giải thích những **điều kiện chặn** không thể dùng điểm số để bù.
- Thiết kế **wave**, điểm kiểm soát go/no-go, di chuyển dữ liệu, xử lý giao dịch đang mở, khả năng quay lui và hypercare.
- Đề xuất một lộ trình khả thi bằng dữ kiện, thay vì chỉ chọn phương án có thời gian ngắn nhất.

## 2. So sánh tổng quan bốn chiến lược

| Tiêu chí | **Big bang** | **Pilot** | **Theo giai đoạn chức năng/quy trình** | **Theo đơn vị tổ chức** |
|---|---|---|---|---|
| **Cách chia phạm vi** | Chuyển toàn bộ phạm vi ERP đã chốt tại một mốc chính | Chuyển một phạm vi đại diện và có kiểm soát trước, sau đó xem xét nhân rộng | Chuyển theo module/nhóm luồng như mua hàng, bán hàng, kho, kế toán | Chuyển từng pháp nhân, nhà máy, chi nhánh, kho hoặc khu vực |
| **Mục đích chính** | Đạt mô hình đích đồng bộ trong một lần | Kiểm chứng trên vận hành thật và học trước khi mở rộng | Giảm quy mô chức năng phải sẵn sàng trong mỗi đợt | Giảm quy mô tổ chức/người dùng phải chuyển đổi mỗi đợt |
| **Phụ thuộc giữa cũ và mới** | Thường ngắn hơn nếu chuyển trọn luồng và ngừng hệ thống cũ nhanh | Thường tồn tại trong thời gian thử và nhân rộng | Có thể cao vì một giao dịch chạy qua nhiều hệ thống theo chức năng | Có thể cao với master data chung, giao dịch liên đơn vị và hợp nhất kế toán |
| **Phạm vi sự cố tại một lần go-live** | Có khả năng ảnh hưởng rộng nhất | Giới hạn vào phạm vi pilot nhưng vẫn có tác động thật | Giới hạn theo chức năng, vẫn có thể lan sang toàn quy trình | Giới hạn theo đơn vị, trừ các dịch vụ dùng chung |
| **Khả năng rút kinh nghiệm** | Ít cơ hội chỉnh sau go-live trước khi áp dụng rộng | Cao nếu có thời gian đo và điều kiện exit | Tăng dần theo phân hệ, nhưng kinh nghiệm có thể khó chuyển giữa các chức năng | Cao nếu các đơn vị dùng chung template, dễ lặp lại wave |
| **Áp lực tại cutover** | Cao tại một thời điểm chung | Thấp hơn về quy mô nhưng phải hỗ trợ hai môi trường | Phức tạp ở ranh giới chứng từ/luồng liên hệ thống | Phức tạp ở giao dịch liên đơn vị, phân quyền và số liệu hợp nhất |
| **Tải kiểm thử** | Cần E2E, dữ liệu và toàn bộ phạm vi sẵn sàng trước mốc chung | Kiểm thử phạm vi pilot và cả tương tác với phần chưa triển khai | Kiểm thử nhiều trạng thái tạm và integration bridge | Kiểm thử template chung cộng ngoại lệ mỗi đơn vị |
| **Thời gian duy trì trạng thái hỗn hợp** | Có thể ngắn | Tùy thời gian pilot và số wave tiếp theo | Có thể kéo dài đến khi tất cả quy trình đã chuyển | Có thể kéo dài đến khi tất cả đơn vị đã chuyển |
| **Chi phí đặc thù** | Đội cutover/hypercare tập trung, dự phòng cao điểm | Môi trường và hỗ trợ pilot, đo KPI, nhân rộng | Tích hợp tạm, đối soát chéo, bỏ các cầu nối khi kết thúc | Lặp lại cutover/đào tạo theo wave, duy trì master và giao dịch liên đơn vị |
| **Điều kiện phù hợp** | Phạm vi gắn chặt, dữ liệu sạch, toàn bộ người dùng và hạ tầng sẵn sàng | Có phạm vi đại diện đủ an toàn, mục tiêu đo rõ và cách mở rộng | Quy trình chia được theo ranh giới ổn định và có thiết kế tích hợp tạm | Các đơn vị tách tương đối, có template chung và quản trị dữ liệu liên đơn vị |

Không gắn nhãn **“an toàn nhất”, “nhanh nhất”, “rẻ nhất”** một cách tuyệt đối. Rủi ro phụ thuộc **thiết kế phạm vi**: một big bang ở một chi nhánh nhỏ có thể ít phức tạp hơn pilot tại trung tâm phân phối phục vụ toàn quốc.

## 3. Big bang: chuyển đổi đồng thời toàn bộ phạm vi

### 3.1. Big bang vận hành ra sao?

Đến một mốc chuyển đổi đã phê duyệt, doanh nghiệp dừng hoặc giới hạn nhập mới trên hệ thống cũ, chuyển dữ liệu cuối kỳ và giao dịch mở, kiểm tra đối soát, bật các tích hợp và quyền, rồi mở ERP mới cho **toàn bộ phạm vi đã định nghĩa**. Từ thời điểm đó, ERP mới trở thành nguồn ghi nhận giao dịch chính thức trong phạm vi chuyển đổi.

**“Toàn bộ” luôn phải có phạm vi.** Big bang có thể là toàn bộ ba phân hệ của một công ty, không nhất thiết là toàn tập đoàn; hoặc là toàn bộ công ty trong thị trường A, không bao gồm công ty tại thị trường B. Phải ghi rõ phạm vi để không so hai phương án khác quy mô.

### 3.2. Điểm mạnh

- Có thể giảm thời gian phải vận hành song song các phiên bản quy trình nếu chuyển **trọn luồng E2E**.
- Giảm số lần lặp nghi thức cutover và đóng/mở dữ liệu; giúp người dùng thấy ngay bức tranh tích hợp chung.
- Tránh một số cầu nối tạm giữa phân hệ kế toán và nghiệp vụ mà phương án phân kỳ chức năng phải duy trì.
- Có thể rút ngắn thời gian từ go-live đầu tiên đến lúc phạm vi được chọn vận hành đầy đủ.

### 3.3. Rủi ro và điều kiện tiên quyết

- **Rủi ro tập trung:** lỗi quyền, master data, giá, hạn mức hoặc integration có thể ảnh hưởng đồng thời mua, bán, kho và kế toán.
- Phải hoàn tất **SIT/UAT xuyên phòng ban, thử tải, kiểm thử quyền, rehearsal cutover và đối soát dữ liệu** trên toàn bộ phạm vi trước một cổng chặn.
- Đội key user, helpdesk, IT và đối tác có thể chịu **đỉnh tải hypercare** lớn ngay sau chuyển đổi.
- Cần kế hoạch dừng/mở, thời điểm đóng giao dịch, xác nhận số dư và giới hạn rõ đối với rollback.

**Thí dụ:** một công ty chỉ có một kho và một pháp nhân, các luồng mua–kho–bán–AR–AP dùng chung bộ dữ liệu và không có hệ thống khác dễ giữ lại độc lập. Nếu dữ liệu đã làm sạch, người dùng được đào tạo, giao diện ngân hàng/thuế đã test và doanh nghiệp có một cửa sổ đóng sổ phù hợp, big bang có thể giảm phức tạp cầu nối. Nhưng kết luận phải dựa trên rehearsal và tiêu chí go/no-go, không chỉ vì cấu trúc công ty đơn giản.

### 3.4. Tín hiệu không nên chọn big bang

Chưa đối soát được số dư trọng yếu; nhiều chi nhánh không có đủ key user; chưa thử tích hợp khi timeout/gửi trùng; cấu hình quyền chưa đạt; không có kênh hỗ trợ cao điểm; thiếu phương án xử lý giao dịch đang bay. Các điểm này **không tự được giải quyết bằng việc gọi đợt triển khai là big bang**.

## 4. Pilot: đi thật trên phạm vi đại diện để học và quyết định mở rộng

### 4.1. Pilot khác demo và UAT như thế nào?

**Demo** chứng minh một luồng trong môi trường trình diễn; **SIT/UAT** kiểm thử tính năng và kịch bản theo tiêu chí; **pilot** đưa một phạm vi được duyệt vào **vận hành thật** với khách hàng, dữ liệu, nhân sự và trách nhiệm hỗ trợ thực tế. Pilot cần có kế hoạch quan sát, quyền quyết định dừng/nhân rộng và giới hạn rủi ro được chấp nhận.

Pilot có thể chọn:

- Một **chi nhánh đại diện** có đủ các luồng mua–bán–kho–kế toán.
- Một **nhà máy** có sản xuất, định mức, chất lượng và phân bổ chi phí đúng mức phức tạp cần học.
- Một **nhóm khách hàng hoặc sản phẩm** nếu có thể cô lập giao dịch và dữ liệu; cách này cần kiểm tra ranh giới thật kỹ.
- Một **quy trình** được phép vận hành độc lập, chẳng hạn dịch vụ hỗ trợ hoặc hoạt động nội bộ ít phụ thuộc; không tự giả định đơn bán và công nợ có thể tách dễ dàng.

### 4.2. Cách chọn phạm vi pilot

Pilot không nên chỉ chọn đơn vị “dễ nhất”. Một pilot quá đơn giản có thể tạo cảm giác thành công nhưng không kiểm chứng các tình huống chiếm rủi ro ở những nơi khác. Cần chọn phạm vi **đủ đại diện** theo:

| Tiêu chí đại diện | Câu hỏi xác nhận |
|---|---|
| Quy trình | Có đầy đủ giao, nhận, hoàn trả, hạch toán, đóng kỳ hay chỉ các giao dịch đơn giản? |
| Dữ liệu | Có khách, mã hàng, lô, nhiều đơn vị tính, số dư và các loại ngoại lệ giống rollout sau? |
| Tích hợp | Có dùng CRM/WMS/ngân hàng/thuế hoặc hệ thống nguồn thực tế không? |
| Tải | Có đủ lưu lượng bình thường và tình huống cao điểm để quan sát? |
| Người dùng | Có đa dạng vai trò, ca làm, kỹ năng và phản hồi từ hiện trường? |
| Rủi ro | Có thể giới hạn thiệt hại, hỗ trợ và khôi phục nếu pilot xảy ra lỗi? |
| Khả năng nhân rộng | Các bài học có thể trở thành template, runbook và tiêu chí cho wave sau không? |

Nếu pilot không chứa giao dịch liên công ty, không được tuyên bố nó đã chứng minh sẵn sàng cho rollout có nhiều nghiệp vụ **intercompany**. Cần test bổ sung theo khác biệt phạm vi.

### 4.3. Điều kiện thoát pilot

Pilot phải có ngày đo và **bộ tiêu chí exit** trước khi bắt đầu, ví dụ:

- Các luồng E2E trọng yếu và các kiểm soát bắt buộc hoạt động; không còn lỗi mức chặn.
- Giao dịch giữa ERP và hệ thống ngoại vi được đối soát theo ngưỡng phê duyệt.
- Số dư phải thu/phải trả/tồn kho và sổ cái tại mốc chốt khớp; ngoại lệ có quyết định hợp lệ.
- Thời gian xử lý đơn, giao hàng, tỷ lệ lỗi hoặc ticket nằm trong dải mục tiêu đã thống nhất.
- Key user và bộ phận BAU có thể thực hiện tác vụ vận hành mà không lệ thuộc hoàn toàn vào đối tác.
- Các thay đổi rút ra từ pilot đã được đưa vào phiên bản template, test hồi quy và hướng dẫn sử dụng.

**Pilot chỉ thành công về học tập nếu nhóm ghi được điều gì cần giữ, điều gì phải sửa và điều kiện mở rộng.** “Không có sự cố trong tuần đầu” chưa đủ để suy ra khả năng khóa sổ cuối tháng hoặc xử lý cao điểm.

## 5. Triển khai theo giai đoạn: chia chức năng hoặc quy trình

### 5.1. Chia theo nhóm chức năng không đồng nghĩa chia được nghĩa vụ nghiệp vụ

Ví dụ một doanh nghiệp dự kiến:

1. Đợt 1: master data và mua hàng.
2. Đợt 2: kho và bán hàng.
3. Đợt 3: tài chính và báo cáo.

Vấn đề là **mua hàng phát sinh phải trả, nhập kho phát sinh giá trị tồn, bán hàng phát sinh phải thu và giá vốn**. Nếu chỉ chuyển màn hình mua hàng nhưng chưa chuyển kế toán, phải có thiết kế giao dịch nào được hạch toán ở đâu, dữ liệu chuyển thế nào, ai đối soát và cách tránh trùng số dư.

Vì vậy, phân kỳ chức năng cần lập bản đồ **quy trình xuyên suốt**, chứ không chỉ nhìn sơ đồ menu module.

### 5.2. Ưu điểm

- Giới hạn số chức năng cần hoàn thành và người dùng phải thay đổi trong mỗi đợt.
- Có thể ưu tiên tính năng tạo giá trị hoặc tháo gỡ điểm nghẽn sớm.
- Dễ phân bổ nhóm SME chuyên môn và tập trung đào tạo theo quy trình từng thời điểm.
- Có cơ hội điều chỉnh thiết kế cho chức năng chưa chuyển dựa trên vận hành thực tế của đợt trước.

### 5.3. Thách thức đặc thù

| Ranh giới | Nguy cơ trong giai đoạn hai hệ thống cùng tồn tại | Cần thiết kế |
|---|---|---|
| **Mua hàng mới – kế toán cũ** | ERP mới nhận hàng nhưng AP/GL vẫn trên hệ thống cũ | Chuyển thông tin nhận, hóa đơn và bút toán một lần; số dư trung gian, đối soát ngày/kỳ. |
| **Kho mới – bán hàng cũ** | Đơn bán giữ tồn trong hệ thống cũ nhưng xuất ở hệ thống mới | Nguồn tồn khả dụng chuẩn, reservation, mapping đơn/giao, chống xuất hai lần. |
| **Bán hàng mới – AR cũ** | Hóa đơn/tín dụng trên hệ thống mới, tiền và công nợ ở hệ thống cũ | Tham chiếu hóa đơn/khách, matching khoản thu, credit note, khóa hạn mức. |
| **Tài chính mới – nghiệp vụ cũ** | Giao dịch mua/bán ở cũ phải đưa sang GL mới đúng kỳ | Giao diện sổ, tài khoản, pháp nhân, phân loại thuế và kiểm soát journal. |
| **Dữ liệu chủ chia nhiều nơi** | Sửa cùng khách hàng/mã hàng ở hai hệ thống | Master-of-record, quy trình sửa, thời điểm đồng bộ và xử lý xung đột. |

**Chi phí cầu nối tạm** có thể gồm phát triển/duy trì interface, đối soát mỗi ngày, hỗ trợ, kiểm thử hồi quy và loại bỏ cầu nối sau khi hệ thống đích hoàn chỉnh. TCO của cách phân kỳ phải tính cả thời gian ở trạng thái hỗn hợp.

### 5.4. Khi nào phù hợp?

Phù hợp khi có nhóm chức năng **ít phụ thuộc** hoặc có thể định nghĩa rõ ranh giới dữ liệu, sự kiện và trách nhiệm ghi sổ. Ví dụ, quản lý tài sản hoặc một quy trình nội bộ có thể có đường chuyển giao riêng. Ngược lại, việc cố tách *order-to-cash* thành “bán hàng hôm nay, kho tháng sau, AR quý sau” có thể sinh nhiều rủi ro hơn lợi ích.

Không nên gắn kế toán là “bước cuối” theo thói quen; nếu yêu cầu đối soát và báo cáo hợp nhất không cho phép kế toán ở lại hệ thống cũ, cần điều chỉnh cách phân kỳ hoặc chọn trục khác.

## 6. Triển khai theo đơn vị: chuyển từng chi nhánh, pháp nhân, nhà máy hoặc kho

### 6.1. Bản chất

Rollout theo đơn vị đưa **một bộ quy trình tương đối trọn vẹn** vào ERP mới cho từng nhóm tổ chức, sau đó nhân rộng **template chung**. Trục phân chia có thể theo **pháp nhân, chi nhánh, nhà máy, trung tâm phân phối, vùng bán hàng** hoặc tổ hợp, nhưng phải nhất quán với cấu trúc dữ liệu và quyền hạch toán thực tế.

Thí dụ:

~~~text
Template ERP chung: quy trình, cấu hình cốt lõi, dữ liệu chuẩn, kiểm soát
                                |
            +-------------------+--------------------+
            |                   |                    |
            v                   v                    v
        Wave 1               Wave 2               Wave 3
      Đơn vị A             Đơn vị B              Đơn vị C
       (pilot)          (nhân rộng có      (nhân rộng sau
                         điều chỉnh)        xác nhận)
~~~

Trong ví dụ này, wave 1 đồng thời là **pilot** nếu có tiêu chí quan sát và quyết định mở rộng. Wave 2 và wave 3 là rollout theo đơn vị; không cần gọi mọi wave là một pilot mới.

### 6.2. Lợi ích

- Giới hạn số người dùng và giao dịch phải cutover trong từng đợt.
- Có thể sử dụng lại cấu hình, script chuyển đổi, dữ liệu kiểm thử, tài liệu đào tạo và runbook.
- Đội hỗ trợ có thể học sau wave đầu, tăng năng lực trước các wave sau.
- Phù hợp với tổ chức nhiều đơn vị có mức độ sẵn sàng, ngôn ngữ, hạ tầng hoặc nhu cầu vận hành khác nhau.

### 6.3. Rủi ro tại ranh giới tổ chức

| Vấn đề | Rủi ro | Điều kiện phải chứng minh |
|---|---|---|
| **Khách hàng/nhà cung cấp chung** | Một hồ sơ được sửa ở cả ERP cũ và mới; mã không nhất quán | Quyền sở hữu dữ liệu chuẩn, ID tương ứng, đồng bộ và đối soát. |
| **Hàng chuyển kho/liên công ty** | Một bên đã xuất nhưng bên kia chưa nhận; hàng đang đi đường và công nợ nội bộ lệch | Sự kiện chuyển giao, in-transit, intercompany AR/AP và quy tắc cut-off. |
| **Đơn hàng phục vụ qua nhiều kho** | Chi nhánh A bán nhưng kho B chưa chuyển ERP | Nguồn tồn chính thức, cơ chế reservation, chuyển thông điệp fulfillment và đối soát. |
| **Tài chính tập trung/hợp nhất** | Khác chart of accounts, kỳ, tỷ giá, số liệu hợp nhất | Mapping GL, pháp nhân, luồng journal, đối soát và khóa kỳ. |
| **Phân quyền nhiều đơn vị** | Nhân viên nhìn dữ liệu ngoài phạm vi hoặc không thể hỗ trợ chéo hợp lệ | Role matrix, phân vùng dữ liệu, quyền đặc quyền và kiểm thử SoD. |
| **Biến thể địa phương** | Template không đáp ứng yêu cầu pháp lý hoặc vận hành riêng | Fit-gap theo đơn vị, quyết định ngoại lệ, kiểm thử và tài liệu cập nhật. |

**Không phải mọi chi nhánh đều là một đơn vị có thể cutover độc lập.** Nếu tất cả chi nhánh dùng chung một sổ tồn kho duy nhất, một hệ thống bán hàng chung hoặc chung tài khoản ngân hàng không tách được dữ liệu, việc chuyển theo chi nhánh có thể đòi hỏi kiến trúc trung gian phức tạp. Trước khi chọn, phải kiểm tra **ranh giới giao dịch và quyền ghi sổ**.

## 7. Tổ hợp chiến lược: chọn trục chia và vòng học tập

Một chương trình triển khai thực tế có thể sử dụng kết hợp:

| Mô hình lai | Khi hữu ích | Điều cần ghi rõ |
|---|---|---|
| **Pilot một đơn vị rồi rollout theo đơn vị** | Có template dùng chung, đơn vị tương đối tách được | Pilot phải đại diện; tiêu chí exit và điều kiện điều chỉnh template trước wave sau. |
| **Big bang bên trong từng đơn vị, nhân rộng nhiều wave** | Muốn giữ trọn luồng mua–bán–kho–kế toán trong mỗi đơn vị nhưng không cutover toàn tập đoàn một lần | Định nghĩa một đơn vị “trọn luồng” và các tích hợp xuyên đơn vị. |
| **Phân kỳ chức năng chung rồi rollout từng đơn vị** | Một nền tảng dùng chung có thành phần ít phụ thuộc cần mở trước | Thiết kế cầu nối, nguồn ghi sổ và kết thúc từng giai đoạn. |
| **Pilot quy trình rồi big bang phạm vi còn lại** | Muốn kiểm chứng một số quy tắc trọng yếu trước cutover lớn | Quy trình pilot có thật sự đại diện và tách được không; điều kiện đóng khoảng trống. |

**Không tự coi mô hình lai là an toàn hơn.** Mỗi trục chia thêm có thể tạo **ma trận trạng thái hỗn hợp**: đơn vị A đã dùng ERP mới nhưng chỉ module bán hàng; đơn vị B dùng ERP cũ; GL tập trung trên một hệ thống thứ ba. Mọi trạng thái kết hợp phải có chủ dữ liệu, hợp đồng tích hợp, đối soát và support.

### Đặt câu hỏi theo thứ tự

1. Có thể chia **phạm vi tổ chức** mà không làm đứt luồng liên đơn vị không?
2. Có thể chia **quy trình** mà không làm mất khả năng hạch toán và đối soát không?
3. Có một phạm vi **đại diện và được phép vận hành thật** để pilot không?
4. Có đủ nguồn lực để lặp lại nhiều wave và duy trì cũ–mới trong thời gian đó không?
5. Nếu không thể chia an toàn, **big bang có đạt toàn bộ cổng sẵn sàng** trước ngày go-live không?

## 8. Bộ tiêu chí để lựa chọn chiến lược

Việc ra quyết định nên gồm **hai lớp**: điều kiện chặn (*hard gate*) và đánh giá có trọng số. Chỉ các phương án đáp ứng được điều kiện chặn mới được chấm điểm hoặc khuyến nghị.

### 8.1. Những điều kiện chặn cần xác nhận

| Điều kiện | Tại sao không nên lấy điểm cao ở mục khác để bù? |
|---|---|
| **Tuân thủ và kiểm soát bắt buộc** | Chuyển đổi không được tự loại bỏ kiểm soát quyền, báo cáo, chứng từ hoặc nghĩa vụ pháp lý đã được xác nhận. |
| **Tính toàn vẹn giao dịch tài chính** | Không thể chấp nhận hai hệ thống ghi trùng cùng hóa đơn, tiền, tồn hoặc bút toán chỉ vì lộ trình rẻ hơn. |
| **Nguồn dữ liệu/chứng từ có hiệu lực** | Mỗi thời điểm phải xác định hệ thống ghi nhận chính thức cho từng đối tượng và cách cập nhật sang bên còn lại. |
| **Kiểm thử E2E và đối soát** | Từng module chạy tốt không thay thế kiểm thử mua–kho–AP, bán–giao–AR–thu tiền và khóa sổ. |
| **Năng lực BAU và ứng phó sự cố** | Nếu không có người xử lý giao dịch, lỗi và rollback/forward-fix, rollout có thể làm đứt vận hành. |
| **Dữ liệu và cửa sổ cutover thực tế** | Thiếu phương án xử lý giao dịch đang bay, số dư và cut-off sẽ gây sai lệch dù phương án về lý thuyết thuận lợi. |

Nếu một điều kiện chặn chưa đáp ứng, giải pháp là **thiết kế biện pháp phù hợp và phê duyệt lại**, không sửa điểm số cho qua.

### 8.2. Các tiêu chí có thể chấm

- Mức rủi ro gián đoạn kinh doanh.
- Độ phức tạp tích hợp cũ–mới và quy trình xuyên suốt.
- Khả năng học, điều chỉnh template và nhân rộng.
- Độ khó di chuyển và đối soát dữ liệu tại từng mốc.
- Chi phí dự án, chi phí vận hành song song, yêu cầu tiến độ.
- Khác biệt địa phương, năng lực key user và năng lực hỗ trợ.

Thang điểm **1 = ít thuận lợi, 5 = rất thuận lợi** chỉ có ý nghĩa khi có định nghĩa và bằng chứng. Ví dụ, điểm 5 về tích hợp nghĩa là ít cầu nối và dễ kiểm soát trong phạm vi đã xác nhận, không phải “đội tích hợp cảm thấy dễ”.

## 9. Ví dụ chấm điểm có trọng số cho một doanh nghiệp nhiều đơn vị

Giả sử một tập đoàn thương mại có **ba đơn vị A, B, C**, cùng dùng các quy trình mua–bán–kho–kế toán mục tiêu, có dữ liệu khách hàng dùng chung nhưng hoạt động kho tại mỗi đơn vị phần lớn tách biệt. Nhóm dự án đã kiểm tra sơ bộ và cho rằng **cả bốn phương án có thể đáp ứng hard gate nếu triển khai đủ biện pháp kiểm soát**. Điểm dưới đây **chỉ là ví dụ học tập**, không phải kết luận từ sản phẩm ERP hoặc báo giá thật.

### 9.1. Ma trận chấm điểm

| Tiêu chí | Trọng số | Big bang | Pilot | Theo chức năng | Theo đơn vị |
|---|---:|---:|---:|---:|---:|
| Giới hạn rủi ro gián đoạn | **25%** | 2 | 4 | 4 | 4 |
| Đơn giản hóa tích hợp/cầu nối cũ–mới | **20%** | 4 | 3 | 2 | 3 |
| Khả năng học và nhân rộng | **15%** | 1 | 5 | 3 | 4 |
| Dễ kiểm soát chuyển đổi/đối soát theo mỗi mốc | **15%** | 2 | 4 | 3 | 4 |
| Phù hợp ngân sách và yêu cầu thời gian hiện tại | **15%** | 5 | 2 | 3 | 3 |
| Phù hợp khác biệt địa phương | **10%** | 2 | 3 | 3 | 5 |
| **Tổng trọng số** | **100%** | | | | |
| **Điểm có trọng số (trên 5)** | | **2,70** | **3,55** | **3,05** | **3,75** |

Công thức:

\[
\text{Score(strategy)} =
\frac{\sum_{i=1}^{n}\left(w_i \times s_i\right)}{100},
\]

trong đó \(w_i\) là trọng số phần trăm và \(s_i\) là điểm 1–5 của phương án ở tiêu chí \(i\).

Chẳng hạn:

\[
\text{Score}_{\text{theo đơn vị}} =
\frac{25\times4+20\times3+15\times4+
15\times4+15\times3+10\times5}{100}=3{,}75.
\]

### 9.2. Diễn giải quyết định

Trong giả định này, **rollout theo đơn vị có điểm cao nhất (3,75)**, nhưng nhóm nên đề xuất **pilot tại đơn vị A rồi nhân rộng theo đơn vị** nếu A đủ đại diện và ranh giới giao dịch liên đơn vị có thể kiểm soát. Lý do không phải điểm 3,75 tự động ra quyết định, mà vì phương án kết hợp cho phép:

1. Chuyển **trọn luồng E2E của A** thay vì chia nhỏ bán–kho–AR bên trong A.
2. Quan sát vận hành thật trước khi thay đổi B và C.
3. Chuẩn hóa template, kịch bản thử, dữ liệu và runbook sau A.
4. Giữ cửa sổ hỗ trợ từng wave trong khả năng đội dự án.

**Nhưng** nếu A và B có rất nhiều giao dịch chuyển kho hoặc công nợ nội bộ không có giải pháp đối soát khả thi, phương án theo đơn vị có thể **không vượt hard gate**, dù điểm tính toán cao. Khi ấy phải thay đổi kiến trúc/cách chia phạm vi hoặc xét phương án khác. Điểm số chỉ hỗ trợ minh bạch hóa thảo luận, không thay thế quyết định có thẩm quyền.

### 9.3. Kiểm tra độ nhạy của ma trận

Nếu doanh nghiệp ưu tiên **go-live toàn bộ trước một thời hạn bắt buộc**, trọng số “phù hợp thời gian” có thể tăng và thứ tự điểm thay đổi. Nếu không đủ đội hỗ trợ nhiều wave, điểm về nguồn lực của pilot/rollout theo đơn vị cũng phải giảm sau khi kiểm tra thực tế. Mọi thay đổi trọng số và lý do cần được ghi phiên bản, không sửa sau khi biết kết quả chỉ để hợp thức hóa phương án ưa thích.

## 10. Thiết kế wave rollout theo đơn vị từ ví dụ A–B–C

Giả sử chương trình chọn **pilot A → wave B → wave C**, mỗi wave chỉ được mở sau khi điều kiện rút kinh nghiệm và sẵn sàng của wave kế tiếp được xác nhận.

| Đợt | Phạm vi đưa vào ERP mới | Điều kiện trước khi mở | Bằng chứng cần có để kết thúc |
|---|---|---|---|
| **Wave 0 – template và rehearsal** | Cấu hình lõi, luồng E2E, tích hợp, dữ liệu mẫu của A/B/C; chưa có giao dịch thật | Baseline fit-gap, phân quyền, kế hoạch dữ liệu, nguồn lực và runbook đã duyệt | SIT/UAT trọng yếu, diễn tập cutover, số liệu reconciliation mẫu và lỗi chặn đã xử lý. |
| **Wave 1 – pilot A** | Đơn vị **A**: mua, kho, bán, công nợ, kế toán liên quan | Dữ liệu A sạch và đủ, người dùng được đào tạo, ranh giới với B/C đã test | Đối soát A, KPI vận hành thật, lỗi và bài học; chủ quy trình/IT/finance ký exit. |
| **Wave 2 – B** | Đơn vị **B** theo template đã cập nhật | Gap riêng B, số dư mở B, intercompany A–B, UAT hồi quy và nguồn lực support | Số liệu B, liên kết A–B, báo cáo tài chính tập trung và checklist BAU đạt. |
| **Wave 3 – C** | Đơn vị **C**, tích hợp với A/B | Khả năng xử lý tải tăng, biến thể C, dữ liệu nguồn, phân quyền và năng lực support | Tất cả đơn vị vận hành; đối soát và ổn định toàn phạm vi, đóng cầu nối tạm. |

**Một wave phải có điểm chốt và người phê duyệt riêng**; ngày trên lịch chưa đủ. Lặp lại kiểm thử toàn bộ template cho từng wave khi có thay đổi quan trọng, chứ không giả định kết quả ở A chứng minh tự động B/C đã sẵn sàng.

### Chọn đơn vị pilot không chỉ theo quy mô nhỏ

Nếu A có 15% doanh số nhưng 90% giao dịch đơn giản, còn B có lô/serial và chuyển kho liên công ty, A có thể là pilot giới hạn tải nhưng **không đại diện cho mọi rủi ro**. Cần ghi “đã kiểm chứng quy trình nào tại A” và bổ sung rehearsal/SIT cho các biến thể B; không báo cả chương trình đã đạt chỉ vì pilot A không có lỗi.

## 11. Phụ thuộc nghiệp vụ quyết định cách chia wave

### 11.1. Xác định quy trình phải đi cùng nhau

| Quy trình | Thành phần liên kết | Lý do không nên tách cơ học |
|---|---|---|
| **Procure-to-pay (P2P)** | Yêu cầu mua → PO → nhận kho → hóa đơn NCC → AP → chi tiền | Một bước đổi hệ thống có thể làm mất phần còn mở PO, gây lệch tồn hoặc công nợ. |
| **Order-to-cash (O2C)** | Nhận đơn → kiểm tra tín dụng/tồn → giao → hóa đơn → AR → thu tiền | Phải truy được cùng dòng đơn/giao/hóa đơn/thu và xử lý trả hàng. |
| **Record-to-report (R2R)** | Subledger kho/AR/AP → bút toán GL → kết chuyển/đóng kỳ → báo cáo | Một phần nghiệp vụ ở ERP cũ có thể cần đẩy journal sang GL mới theo cut-off. |
| **Master data và phân quyền** | Khách, NCC, mã hàng, tài khoản, vai trò và tổ chức | Các luồng dùng chung ID và kiểm soát; sửa cùng master tại nhiều nơi tạo sai lệch. |
| **Intercompany** | Bán nội bộ, chuyển kho, phải thu/phải trả nội bộ, bút toán hợp nhất | Hai pháp nhân có thể ghi giao dịch khác thời điểm và tạo chênh lệch kỳ. |

Một phương án chia wave **được phép** sử dụng kết nối tạm, nhưng phải chỉ ra chi phí, độ trễ chấp nhận, chủ sở hữu, cách đối soát và ngày ngừng sử dụng các kết nối đó.

### 11.2. Ma trận hệ thống ghi sổ trong thời gian chuyển tiếp

| Đối tượng | Đơn vị A sau wave 1 | Đơn vị B/C trước wave của họ | Cách phối hợp tối thiểu |
|---|---|---|---|
| Đơn mua, phiếu nhận, AP nội bộ đơn vị | ERP mới của A | ERP cũ của B/C | Không ghi cùng một chứng từ nguồn ở cả hai; dùng ID tham chiếu để đối soát. |
| Đơn bán, giao và AR đơn vị | ERP mới của A | ERP cũ của B/C | Giao dịch cross-unit có người chốt luồng và bản ghi nguồn chính thức. |
| Master khách/NCC/mã hàng dùng chung | Hệ thống master được chỉ định | Hệ thống master được chỉ định | Một **system of record** rõ ràng, đồng bộ có kiểm soát thay vì “hai nơi đều được sửa”. |
| Chuyển kho/liên công ty A ↔ B/C | Phần ghi của A trong ERP mới | Phần ghi của B/C trong ERP cũ | Lệnh chuyển, in-transit, AR/AP nội bộ và xác nhận hai bên theo cùng khóa giao dịch. |
| Báo cáo hợp nhất | Thu dữ liệu A theo mapping mới | Thu dữ liệu B/C theo mapping cũ | Chuẩn tài khoản, pháp nhân, loại tiền, kỳ, mapping và đối soát tổng hợp. |

**Không lấy một bảng chung thay thiết kế chi tiết.** Cần bảng source-of-truth theo **đối tượng + đơn vị + ngày hiệu lực + trạng thái giao dịch**, gồm quyền tạo/sửa/hủy, định danh và cách xử lý sự kiện gửi muộn. Nếu master data chưa có nguồn chuẩn, đó là việc cần giải trước khi mở rộng rollout.

## 12. Di chuyển và đối soát dữ liệu qua từng chiến lược

### 12.1. Những nhóm dữ liệu không thể chỉ “copy hết”

- **Master data:** khách hàng, nhà cung cấp, hàng hóa, đơn vị tính, lô/serial, chart of accounts, địa điểm, điều kiện thanh toán, giá và quyền.
- **Giao dịch mở:** PO/SO chưa hoàn thành; giao đã thực hiện chưa lập hóa đơn; hóa đơn công nợ mở; khoản thu chưa phân bổ; hàng chuyển kho; đơn hoàn trả và tranh chấp.
- **Số dư:** tồn số lượng/giá trị theo kho/lô, AR/AP theo đối tượng và chứng từ, GL/opening balances, tiền, tài khoản trung gian.
- **Lịch sử tham chiếu:** ID nguồn, ID đích, bản ghi đã hạch toán ở hệ cũ, tài liệu phục vụ truy vết nhưng **không kích hoạt lại bút toán**.
- **Tích hợp đang bay (*in-flight*):** lệnh đã gửi nhưng chưa phản hồi, POD đến chậm, sao kê ngân hàng phát sinh gần mốc chốt.

### 12.2. Quy tắc chống ghi trùng tại cutover

Đối với từng đối tượng, xác định **giao dịch nào được tính vào số dư mở** và **giao dịch nào được chuyển tiếp như một chứng từ chưa hoàn tất**.

**Ví dụ:** hệ thống cũ đã ghi một hóa đơn bán chịu 50 triệu VND và số dư phải thu 50 triệu đã nằm trong **opening AR** của ERP mới. Nếu chương trình migration còn tạo lại hóa đơn đó như một hóa đơn phát sinh mới ghi Nợ AR 50 triệu, tổng phải thu có thể bị tăng lên **100 triệu**. Cần phân biệt **bản ghi lịch sử chỉ để tra cứu** với **chứng từ mới được phép hạch toán**.

Tương tự, PO còn mở 40 chiếc phải được chuyển với **đúng phần chưa nhận**, không biến thành PO mới 100 chiếc nếu 60 chiếc đã nhận và tồn đầu kỳ ERP mới đã bao gồm số đó.

### 12.3. Kỳ đối soát và trách nhiệm

| Kiểm tra | Đơn vị và thời điểm cần chốt | Người xác nhận thường gặp |
|---|---|---|
| Master và mã nguồn–đích | Số bản ghi hợp lệ, trùng, thiếu trường theo đơn vị và lần tải | Chủ dữ liệu |
| PO/SO mở | Số lượng/giá trị theo dòng, trạng thái chưa hoàn thành | Chủ quy trình mua/bán |
| Tồn kho | Kho, lô/serial, vị trí, số lượng và giá trị tại mốc chốt | Kho và kế toán kho |
| AR/AP mở | Chứng từ, đối tượng, ngày đến hạn, tiền tệ, số còn phải thu/trả | Kế toán công nợ |
| GL và tài khoản trung gian | Pháp nhân, kỳ, tài khoản, số dư Nợ/Có và nguyên nhân lệch | Kế toán trưởng/Finance theo thẩm quyền |
| Giao dịch liên đơn vị | In-transit, chuyển kho, AR/AP nội bộ, chênh lệch thời điểm | Chủ giao dịch hai bên và tài chính tập trung |
| Integration backlog | Message ID, thời điểm sự kiện, lần nhận, kết quả xử lý, lỗi còn treo | IT tích hợp và chủ quy trình |

Đối soát phải có **cùng ngày/giờ chốt, cùng đơn vị đo và phạm vi**. Với rollout theo đơn vị, kỳ kiểm soát của A có thể khác B; vẫn phải hòa giải số liệu liên công ty trong báo cáo hợp nhất. Không báo dữ liệu “khớp 99,9%” nếu 0,1% còn lại là sai lệch số dư quan trọng chưa được cấp có thẩm quyền xử lý.

## 13. Cutover, go/no-go và cách xử lý khi cần quay lui

### 13.1. Một runbook có thể thực thi

Ví dụ minh họa các **bước tương đối** tại một wave, không phải lịch bắt buộc:

| Mốc | Hành động | Chứng cứ/đầu ra |
|---|---|---|
| **T−7 ngày** | Xác minh nguồn dữ liệu, quyền truy cập, kết quả diễn tập, danh sách lỗi và kế hoạch trực | Readiness report có chủ xác nhận. |
| **T−1 ngày** | Đóng các thay đổi không thiết yếu, kiểm tra batch cuối, sao lưu và phương án liên lạc | Baseline cấu hình, backup đã kiểm tra khả năng phục hồi theo chính sách. |
| **T−0: khóa giao dịch** | Dừng/giới hạn tạo mới tại hệ cũ trong phạm vi wave, chốt mốc nghiệp vụ | Bằng chứng cut-off, danh sách in-flight, người quyết định. |
| **T+0: tải và đối soát** | Chuyển dữ liệu delta, đối chiếu PO/SO, tồn, AR/AP/GL, kiểm tra quyền và tích hợp | Reconciliation được các chủ sở hữu ký hoặc ghi ngoại lệ đủ quyền. |
| **T+0: quyết định** | Họp go/no-go với bằng chứng cụ thể, xác nhận kênh support | Biên bản quyết định và điều kiện kèm theo. |
| **T+1 đến T+n** | Vận hành thật và hypercare; đối soát hằng ngày ban đầu | Ticket, KPI, số liệu giao dịch, lỗi và tiến trình khắc phục. |
| **Kết thúc hypercare** | Xem tiêu chí ổn định và năng lực BAU | Biên bản bàn giao, SLA và chủ vận hành. |

**T là mốc go-live dự kiến của từng wave**, không phải một giờ cố định có thể áp dụng cho mọi doanh nghiệp. Cửa sổ khóa sổ và giờ giao dịch ngân hàng, kho hoặc vận tải phải được tính riêng.

### 13.2. Quyết định go/no-go thuộc thẩm quyền nào?

PM điều phối trạng thái nhưng thường không thể đơn phương chấp nhận sai số dư hoặc bỏ kiểm soát an toàn. Cấu trúc trách nhiệm điển hình:

| Vai trò | Xác nhận chuyên môn |
|---|---|
| **Chủ quy trình nghiệp vụ** | Luồng mua–bán–kho–tài chính và ngoại lệ có thể vận hành. |
| **Chủ dữ liệu và kế toán** | Đối soát master, tồn, công nợ, GL và tiêu chí khóa kỳ. |
| **IT/kiến trúc và an toàn thông tin** | Tích hợp, quyền, bảo mật, hiệu năng, giám sát, backup/restore. |
| **Đối tác triển khai** | Bằng chứng cấu hình, migration, test, runbook, lỗi và khả năng hỗ trợ. |
| **Người quyết định go/no-go được ủy quyền** | Chấp nhận hoặc không chấp nhận chuyển đổi theo điều lệ dự án, rủi ro và điều kiện bắt buộc. |

Phải có **ngưỡng lỗi chặn và điều kiện đối soát** đã thống nhất trước thời điểm xét. Nếu ngoại lệ được cho phép, cần ghi người duyệt, kiểm soát bù, hạn xử lý và rủi ro còn lại. Không dùng tỷ lệ UAT pass cao để bỏ qua lỗi đã được xác định là chặn go-live.

### 13.3. Rollback không phải nút “Undo”

Trước khi bật hệ thống mới, cần biết **điểm chưa thể quay lui tự động**. Sau khi ERP mới đã phát hành hóa đơn hợp lệ, gửi lệnh chuyển tiền, giao hàng hoặc tạo chứng từ ngoài hệ thống, quay về hệ cũ có thể không chỉ là khôi phục database.

Phương án khôi phục phải định nghĩa:

1. **Điểm quyết định:** khi nào được rollback theo kế hoạch, ai có quyền ra lệnh?
2. **Giao dịch đã phát ra bên ngoài:** hóa đơn, giao hàng, ngân hàng, API đối tác phải xử lý bằng chứng từ hợp lệ và thông báo thích hợp; không âm thầm xóa lịch sử.
3. **Dữ liệu phát sinh từ lúc go-live:** chuyển lại, đồng bộ bù hay khóa hệ cũ theo phạm vi?
4. **Kiểm tra phục hồi:** tồn, công nợ, tiền, chứng từ, quyền và hoạt động tích hợp sau rollback.
5. **Phương án forward-fix:** nếu quay lui không an toàn, ai phê duyệt sửa tiến, giới hạn giao dịch và nguồn lực hỗ trợ?

**Rollback cần được diễn tập theo loại sự cố**. Một bản backup thành công không chứng minh chắc chắn phục hồi toàn chuỗi nghiệp vụ và tích hợp sẽ thành công.

## 14. Quản trị chi phí, nguồn lực và thời gian ở các wave

Rollout nhiều wave có thể giảm phạm vi rủi ro một lần nhưng tăng **chi phí lặp lại và thời gian cũ–mới cùng hoạt động**. Cần mô hình ngân sách theo vòng đời thay vì chỉ so tiền triển khai ban đầu.

### 14.1. Các nhóm chi phí

| Hạng mục | Big bang | Pilot/phân kỳ/theo đơn vị |
|---|---|---|
| Chuẩn hóa template, thiết kế, xây dựng và kiểm thử lõi | Tập trung trước một mốc | Có phần dùng chung, cần quản lý phiên bản giữa các wave |
| Data migration và reconciliation | Một đợt lớn, rủi ro cao điểm | Lặp theo phạm vi nhưng có thể tái sử dụng script |
| Cutover và hypercare | Một cao điểm nguồn lực lớn | Nhiều lần trực và đối soát, tải mỗi đợt thường nhỏ hơn |
| Tích hợp cũ–mới | Có thể ngắn hơn nếu chuyển trọn phạm vi | Cầu nối tạm, giám sát, nguồn master và đối soát nhiều kỳ |
| Đào tạo và change management | Đồng thời nhiều người dùng | Theo wave, lặp đào tạo, key user hỗ trợ chéo |
| License/hạ tầng/hỗ trợ | Có thể chuyển phạm vi nhanh | Có thể trả song song hệ cũ và mới; phải kiểm tra hợp đồng |
| Đội hỗ trợ sau nghiệm thu | Cần tăng trực cao điểm | Tăng dần BAU, phải duy trì năng lực trong nhiều wave |

### 14.2. Ví dụ tính chi phí chuyển đổi theo wave

Giả sử **chỉ để so phương pháp**, tất cả phương án đều có chi phí xây template ERP chung là **2,40 tỷ VND**, không tính thêm vào chênh lệch giữa các phương án. Nhóm lập kế hoạch ước tính:

- **Big bang:** một đợt cutover/hypercare toàn phạm vi giá **0,75 tỷ** và chi phí duy trì hai hệ thống trong **1 tháng × 0,08 tỷ/tháng = 0,08 tỷ**.
- **Ba wave theo đơn vị:** **0,30 tỷ mỗi wave** cho cutover/hypercare; hai hệ thống duy trì song song **6 tháng × 0,08 tỷ/tháng = 0,48 tỷ**.

| Khoản chi ví dụ | Big bang | Ba wave theo đơn vị |
|---|---:|---:|
| Xây template chung | 2,40 tỷ | 2,40 tỷ |
| Cutover/hypercare | 0,75 tỷ | 0,30 × 3 = 0,90 tỷ |
| Chi phí vận hành song song | 0,08 tỷ | 0,48 tỷ |
| **Tổng minh họa** | **3,23 tỷ** | **3,78 tỷ** |
| **Chênh lệch** | | **+0,55 tỷ so với big bang** |

Trong ví dụ, ba wave đắt hơn **0,55 tỷ VND** trong các khoản đã xét, nhưng **không đủ để kết luận big bang tốt hơn**. Số liệu chưa lượng hóa thiệt hại do gián đoạn, chi phí bổ sung giao dịch liên đơn vị, trễ tiến độ, lợi ích học từ pilot hoặc rủi ro phải làm lại. Cũng không giả định rằng chi phí 0,08 tỷ/tháng chắc chắn áp dụng được cho mọi mô hình license.

Khi trình Ban chỉ đạo, cần lập **kịch bản cơ sở, tích cực và bất lợi** cùng độ nhạy về thời gian song song, số lần rehearsal, chi phí support và khả năng gián đoạn; đồng thời kiểm tra hạn mức dòng tiền theo từng kỳ.

### 14.3. Giới hạn nguồn lực có thể quyết định số wave

Đội dự án có 4 key user có thể chỉ đủ kèm một đơn vị trong hai tuần sau go-live. Nếu wave B mở khi wave A chưa thoát hypercare, cùng người có thể phải xử lý sự cố A và tham gia UAT B, làm cả hai thiếu nguồn lực. **Wave phải được xếp theo năng lực hữu hạn thực tế**, có người dự phòng và lịch nghỉ/bàn giao, không chỉ theo mong muốn go-live nhanh.

## 15. KPI và điều kiện nhân rộng giữa các wave

Một chương trình nhiều đợt cần đo **sẵn sàng của wave tới** và **mức ổn định của wave trước**:

| Nhóm chỉ số | Cách dùng | Lưu ý |
|---|---|---|
| **Readiness dữ liệu** | Tỷ lệ kiểm tra, lỗi trùng/trường thiếu, chênh số dư theo loại dữ liệu | Không dùng tỷ lệ bản ghi chung để bỏ qua lỗi tài chính trọng yếu. |
| **SIT/UAT** | Ca E2E và kiểm soát bắt buộc đạt; số Sev1/Sev2 theo quy ước | Mẫu số gồm ca chờ/bị chặn theo quy tắc đã thống nhất; không bỏ ca để tăng tỷ lệ pass. |
| **Cutover rehearsal** | Thời gian chạy, lỗi, thời điểm hoàn tất đối soát, khả năng phục hồi | Đo theo dữ liệu và tải tương đương wave thật. |
| **Độ chính xác nghiệp vụ** | Đơn giao đúng, hóa đơn đúng, AR/AP/GL/stock khớp theo kỳ | Chốt nguồn và đối chiếu liên đơn vị nếu có. |
| **Tích hợp** | Số message lỗi/chờ, thời gian trễ, retry trùng và trạng thái xử lý | Phân biệt sự kiện thật với thời điểm ERP nhận. |
| **Hỗ trợ người dùng** | Ticket theo mức độ, thời gian xử lý, thao tác lỗi lặp lại | Phân tích nguyên nhân do đào tạo, thiết kế, dữ liệu hay bug. |
| **Hiệu năng và tải** | Thời gian phản hồi và số giao dịch trong khung giờ cao điểm | Tải pilot thấp không chứng minh quy mô cả tập đoàn. |
| **Năng lực BAU** | Người vận hành xử lý được tác vụ, runbook, quyền và đầu mối có đủ | Có biên bản nhận bàn giao, không chỉ đã tổ chức đào tạo. |

**Tiêu chí mở wave B phải được phê duyệt trước khi chạy pilot A.** Nếu kết quả A chỉ đạt trong tuần thường nhưng B có cao điểm lớn, cần test bổ sung mức tải B. Không lấy “không còn ticket nghiêm trọng trong hôm nay” làm điều kiện duy nhất.

## 16. Bài tập vận dụng: đề xuất lộ trình cho tập đoàn A–B–C

### Dữ kiện bài tập

Một tập đoàn thương mại có **ba đơn vị A, B, C**, mỗi đơn vị mua, quản lý kho, bán hàng, xuất hóa đơn và theo dõi công nợ. Các đơn vị sử dụng một danh mục khách hàng và hàng hóa chung; A–B thỉnh thoảng có **chuyển kho liên đơn vị**. IT chưa hoàn tất kiểm thử đối soát giao dịch intercompany giữa ERP mới của A và hệ thống cũ của B.

Đội dự án lập bảng điểm minh họa với trọng số **25% rủi ro gián đoạn, 20% độ đơn giản tích hợp, 15% khả năng học, 15% khả năng đối soát cutover, 15% ngân sách/thời gian, 10% khác biệt địa phương**. Điểm bốn phương án được cho:

| Phương án | Gián đoạn | Tích hợp | Học | Cutover | Ngân sách/thời gian | Địa phương |
|---|---:|---:|---:|---:|---:|---:|
| Big bang | 2 | 4 | 1 | 2 | 5 | 2 |
| Pilot | 4 | 3 | 5 | 4 | 2 | 3 |
| Theo chức năng | 4 | 2 | 3 | 3 | 3 | 3 |
| Theo đơn vị | 4 | 3 | 4 | 4 | 3 | 5 |

Để thử kiểm soát cutover của wave A, giả sử có **1.000 đơn bán đang mở** ở hệ thống cũ; trong đó **200 đơn thuộc A**, bao gồm **15 đơn được cập nhật sau lần trích xuất thử** nhưng **trước giờ khóa giao dịch chính thức**. Bản tải cuối đã chốt đúng **200 đơn A hợp lệ**. Tất cả con số chỉ là dữ liệu học tập, không thêm đơn mới sau cut-off và không có hủy hợp lệ trong ví dụ này.

**Yêu cầu:**

1. Tính điểm có trọng số của bốn phương án. Phương án nào có điểm cao nhất?
2. Có được cho A go-live ngay khi điểm phương án theo đơn vị cao nhất, dù đối soát A–B chưa test thành công không? Nêu người có quyền chốt và bằng chứng còn thiếu.
3. Đề xuất lộ trình tối đa **ba wave** cho A–B–C, chỉ rõ đâu là pilot và cách cho phép sang wave tiếp theo.
4. Xác định số đơn bán phải chuyển tại wave A. **15 đơn cập nhật** sau trích xuất thử được xử lý ra sao để không mất và không ghi trùng?
5. Nêu tối thiểu năm deliverable từ fit-gap đến cutover/hypercare và ít nhất ba chỉ số phải theo dõi trong pilot.
6. Với các ước tính chi phí ở mục 14.2, tính chênh lệch chi phí đã xét giữa big bang và ba wave; vì sao chưa thể chọn chỉ bằng chênh lệch đó?

### Gợi ý tự đối chiếu

**Câu 1.** Điểm lần lượt là **big bang 2,70; pilot 3,55; theo chức năng 3,05; theo đơn vị 3,75**, theo tổng tích điểm và trọng số chia 100. “Theo đơn vị” có điểm cao nhất **trong bảng minh họa**, chưa phải quyết định go-live.

**Câu 2.** **Chưa đủ điều kiện** vì ranh giới intercompany A–B chưa có bằng chứng đối soát. Nhóm kỹ thuật/kế toán/chủ dữ liệu phải test cùng giao dịch, mã tham chiếu, hàng đang đi đường và công nợ nội bộ theo tiêu chí đã duyệt. Người có thẩm quyền go/no-go theo điều lệ dự án mới ra quyết định; PM không được tự miễn kiểm soát.

**Câu 3.** Một phương án là **wave 1: pilot A trọn luồng E2E**, **wave 2: B**, **wave 3: C**. Trước wave 2, pilot A phải đạt KPI và các bài học đã được cập nhật vào template; kiểm thử intercompany A–B được phê duyệt. Trước wave 3, đánh giá lại biến thể, tải và nguồn lực support. Nếu A không đại diện cho B/C, thêm ca thử biến thể trong rehearsal chứ không suy ra tất cả đã đạt.

**Câu 4.** Chuyển **200 đơn A**, không chuyển tất cả 1.000 đơn ở hệ thống cũ. **15 đơn cập nhật là một phần của 200 đơn cuối cùng**, không cộng thành 215. Delta migration phải cập nhật đúng 15 bản ghi/phiên bản sau lần tải thử, dùng ID bền vững; đối soát danh sách 200 đơn tại cut-off, trạng thái và số lượng còn mở, tránh tạo bản ghi mới cho mã đã chuyển.

**Câu 5.** Có thể nêu fit-gap log có quyết định, blueprint và ma trận quyền, đặc tả tích hợp liên đơn vị, mapping dữ liệu, báo cáo dry-run, SIT/UAT, cutover runbook, hồ sơ go/no-go, dashboard hypercare và biên bản BAU. KPI gồm AR/AP/stock reconciliation, số lỗi/ticket, tỷ lệ E2E test đạt, thời gian xử lý đơn, tỷ lệ message lỗi hoặc khả năng tự hỗ trợ của key user.

**Câu 6.** Chi phí đã xét: **3,78 − 3,23 = 0,55 tỷ VND**, ba wave cao hơn trong giả định. Chưa đủ cơ sở vì rủi ro gián đoạn, chi phí xử lý intercompany, lợi ích học pilot và chi phí sự cố không được lượng hóa trong bảng. Không coi chi phí chắc chắn là tiêu chí duy nhất khi một phương án chưa qua hard gate.

## 17. Checklist trước khi phê duyệt chiến lược rollout

- [ ] Phạm vi so sánh giữa phương án giống nhau về quy trình, pháp nhân, kho, người dùng, dữ liệu và mức dịch vụ.
- [ ] Đã phân biệt **pilot**, **phân kỳ chức năng**, **chia theo đơn vị** và **big bang trong một phạm vi xác định**; không gọi các cách này loại trừ nhau.
- [ ] Có bản đồ P2P, O2C, R2R, master data, intercompany và tích hợp chỉ rõ các luồng không được cắt đứt.
- [ ] Từng wave có system of record cho PO/SO, tồn, invoice, AR/AP/GL, master và giao dịch liên đơn vị.
- [ ] Có mục tiêu, KPI, phạm vi đại diện và điều kiện exit riêng nếu dùng pilot.
- [ ] Trọng số đánh giá và thang điểm được phê duyệt trước khi chấm; các giả định và dữ liệu nguồn được lưu.
- [ ] Các **hard gate** về kiểm soát, dữ liệu, quyền, kế toán, tích hợp, nguồn lực và đối soát không bị điểm cao che khuất.
- [ ] Mọi trạng thái cũ–mới song song có owner, phương pháp đối soát, mức trễ chấp nhận và kế hoạch gỡ cầu nối tạm.
- [ ] Thiết kế migration phân biệt chứng từ mở, số dư, lịch sử tham chiếu, delta và giao dịch đang bay; đã thử chống tạo trùng.
- [ ] Đã chạy SIT/UAT E2E, test phân quyền, lỗi tích hợp, hồi quy và thử tải theo đúng wave.
- [ ] Cutover có lịch, backup, điểm khóa giao dịch, tiêu chí go/no-go, người phê duyệt, rollback/forward-fix và kế hoạch liên lạc.
- [ ] Nguồn lực SME, key user, support, đối tác và đội BAU phù hợp với số wave đồng thời và lịch hypercare.
- [ ] Ngân sách tính cả rehearsal lặp lại, license/hạ tầng cũ–mới, interface tạm, dữ liệu, đào tạo, support và rủi ro.
- [ ] Sau mỗi wave có kết quả đo, danh sách lỗi, bài học, cập nhật template và quyết định nhân rộng có bằng chứng.
- [ ] Bàn giao vận hành có tài liệu, quyền truy cập, SLA, kênh ticket, đối soát định kỳ và người chủ sở hữu thực tế.

## Kết luận

**Big bang** tập trung chuyển đổi trong một lần, thuận lợi khi cần giữ trọn quy trình và toàn bộ phạm vi đã sẵn sàng, nhưng tập trung rủi ro vận hành. **Pilot** đưa phạm vi đại diện vào vận hành thật để học và xác nhận trước khi nhân rộng. **Triển khai theo giai đoạn chức năng** giảm khối lượng mỗi đợt nhưng có thể tạo các ranh giới tích hợp và hạch toán tạm thời phức tạp. **Triển khai theo đơn vị** giảm phạm vi tổ chức phải chuyển mỗi lần, có thể tái sử dụng template, nhưng phải kiểm soát dữ liệu chung và giao dịch liên đơn vị.

Lựa chọn lộ trình đúng không phải chọn phương án có nhãn “ít rủi ro” hoặc điểm số cao nhất, mà là **chứng minh hệ thống và doanh nghiệp đủ điều kiện thực hiện ở từng cổng**. Một kế hoạch rollout đáng tin cậy phải giữ nguyên tính toàn vẹn giao dịch và số liệu khi chuyển giữa ERP cũ–mới, có người chịu trách nhiệm dữ liệu và quyết định, có bằng chứng E2E/UAT/cutover, dự phòng hỗ trợ, ngân sách vận hành song song và tiêu chí rõ ràng cho việc mở rộng hoặc dừng.
