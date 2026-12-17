# Ước lượng theo deliverable, độ phức tạp và số lượng đơn vị

## 1. Bài toán ước lượng trong triển khai ERP

Trong **ERP_IMPLEMENTATION**, doanh nghiệp phải lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*), thiết kế và cấu hình đến kiểm thử, nghiệm thu, hỗ trợ vận hành. Những công việc như tích hợp hệ thống, phân quyền, chuyển đổi và đối soát dữ liệu, kiểm thử liên phòng ban và *cutover* đòi hỏi nhiều nhóm nhân sự cùng tham gia. Chi phí không thể ước lượng đáng tin cậy chỉ bằng một con số “giá phần mềm ERP”, số lượng tài khoản người dùng hoặc số tháng triển khai.

Một phương án thực tế là ước lượng **từ các sản phẩm bàn giao (*deliverables*)**, điều chỉnh theo **độ phức tạp thực tế** và **số lượng đơn vị phải triển khai**. Ba câu hỏi gốc là:

1. **Cần bàn giao những gì?** Mỗi đầu ra có phạm vi, điều kiện chấp nhận, công việc và người chịu trách nhiệm.
2. **Mỗi đầu ra khó đến đâu?** Quy trình chuẩn hay ngoại lệ; dữ liệu sạch hay phân tán; tích hợp có sẵn hay tùy biến; phân quyền đơn giản hay có yêu cầu kiểm soát phức tạp?
3. **Đầu ra nào dùng chung và đầu ra nào phải lặp lại theo đơn vị?** Một mẫu cấu hình toàn doanh nghiệp có thể dùng lại, nhưng dữ liệu, đào tạo, kiểm thử và chuyển đổi tại từng đơn vị thường vẫn phát sinh công sức riêng.

**Nguyên tắc:** Ước lượng bằng **khối lượng công việc có thể kiểm chứng**, sau đó mới quy đổi sang người-ngày, lịch và chi phí. Kết quả ban đầu là **ước tính có giả định và khoảng bất định**, không phải cam kết chính xác tuyệt đối.

## 2. Xác định deliverable và phạm vi nghiệm thu trước khi tính công

*Deliverable* là kết quả có thể bàn giao và kiểm tra, chẳng hạn ma trận yêu cầu được xác nhận, bộ cấu hình đã kiểm thử, báo cáo đối soát dữ liệu hoặc biên bản UAT đã ký. Hoạt động “họp 10 buổi” chỉ là nỗ lực; đầu ra của nó có thể là tài liệu thiết kế quy trình được các chủ quy trình phê duyệt.

Một cấu trúc phân rã công việc (*Work Breakdown Structure*, WBS) tham khảo:

| Nhóm deliverable | Ví dụ đầu ra có thể nghiệm thu | Công việc thường cần ước lượng |
|---|---|---|
| D01. Khởi động và khảo sát | Phạm vi, sơ đồ quy trình hiện tại/mục tiêu, danh mục yêu cầu, ma trận fit–gap | Phỏng vấn, workshop liên phòng ban, phân tích chênh lệch, phê duyệt thiết kế |
| D02. Thiết kế và cấu hình ERP | Thiết kế giải pháp, cấu hình phân hệ, ma trận vai trò/quyền, mô tả kiểm soát | Cấu hình, chuẩn hóa quy trình, thiết lập phê duyệt, kiểm tra vai trò |
| D03. Tích hợp | Đặc tả ánh xạ, giao diện hoạt động, log và quy trình xử lý lỗi, biên bản SIT | Phân tích API/tệp, xây kết nối, đối soát và thử ngoại lệ |
| D04. Chuyển đổi dữ liệu | Quy tắc ánh xạ, dữ liệu đã làm sạch, công cụ tải, báo cáo đối soát có ký xác nhận | Kiểm kê nguồn, làm sạch, tải thử, kiểm tra chênh lệch, tải thật |
| D05. Kiểm thử và nghiệm thu | Bộ ca SIT/UAT, bằng chứng thử nghiệm, sổ lỗi, biên bản nghiệm thu | Chuẩn bị dữ liệu, thực thi luồng đầu cuối, sửa lỗi, kiểm thử lại |
| D06. Đào tạo và thay đổi | Tài liệu theo vai trò, môi trường thực hành, kết quả đánh giá khả năng thao tác | Đào tạo key user, hướng dẫn nhóm sử dụng, cập nhật SOP |
| D07. Chuyển đổi hệ thống | Runbook *cutover*, diễn tập, kết quả đối soát cuối, quyết định go/no-go | Chuẩn bị và diễn tập, lịch chuyển đổi, sao lưu, kiểm tra sau chuyển đổi |
| D08. Hypercare và bàn giao | Sổ sự cố, dashboard ổn định, tài liệu vận hành, biên bản nhận bàn giao | Trực hỗ trợ, xử lý lỗi, giám sát, chuyển giao sang IT/vận hành |
| D09. Quản trị triển khai | Kế hoạch, báo cáo rủi ro/chi phí, quyết định thay đổi, hồ sơ điều phối | Quản lý dự án, điều phối nhà cung cấp, kiểm soát thay đổi, báo cáo |

Từng deliverable nên có **mã, mô tả đầu ra, phạm vi áp dụng, giả định, phụ thuộc, tiêu chí chấp nhận, người thực hiện và người ký xác nhận**. Ví dụ, “hoàn thành di chuyển dữ liệu” phải có danh sách nhóm dữ liệu, mốc thời gian chốt, quy tắc đối soát và ngưỡng ngoại lệ; nếu không, hai bên có thể ước lượng các phạm vi khác nhau.

### 2.1. Phân biệt đầu ra dùng chung và đầu ra theo từng đơn vị

| Loại công việc | Ví dụ | Cách đếm |
|---|---|---|
| **Dùng chung một lần** | Mẫu quy trình doanh nghiệp, kiến trúc ERP, thiết kế phân quyền chuẩn, bộ framework chuyển đổi dữ liệu | Ước lượng một lần cho phạm vi dùng chung; chỉ cộng thêm khi mẫu thay đổi hoặc mở rộng |
| **Theo tích hợp hoặc phân hệ** | Kết nối hóa đơn điện tử, đồng bộ đơn hàng, báo cáo tùy chỉnh | Đếm từng giao diện/báo cáo với độ phức tạp và đầu ra riêng |
| **Theo đơn vị triển khai** | Làm sạch dữ liệu kho, đào tạo vai trò tại chi nhánh, UAT đặc thù, cutover tại địa điểm | Đếm theo từng đơn vị có hoạt động thực tế |
| **Theo đợt triển khai (*wave*)** | Chuẩn bị go/no-go từng đợt, điều phối và hỗ trợ sau go-live | Đếm số đợt, mức độ chồng lấn và thời gian hỗ trợ |
| **Theo thời gian sử dụng** | Thuê bao ERP, môi trường cloud, hỗ trợ dịch vụ | Đếm người dùng/giao dịch/tài nguyên/tháng hoặc năm theo hợp đồng thực tế |

**Lỗi điển hình:** Nhân toàn bộ ngân sách của đơn vị đầu tiên với số chi nhánh sẽ tính lặp phần thiết kế dùng chung. Ngược lại, lấy tổng công của một pilot rồi áp cho mọi chi nhánh theo tỷ lệ rất nhỏ có thể bỏ sót làm sạch dữ liệu và UAT riêng.

## 3. Phương pháp ước lượng từ dưới lên (*bottom-up*)

### 3.1. Đơn vị đo và công thức

Có thể dùng **người-ngày (*person-day*, PD)**; quy ước minh họa **1 PD = 8 giờ làm việc**. Cần ghi rõ một PD có tính họp, hướng dẫn, viết tài liệu và sửa lỗi thông thường hay chỉ tính giờ trực tiếp thực thi.

Với tập deliverable dùng chung **S** và tập đầu việc theo đơn vị **L**, công thức nền là:

\[
E_{\text{total}} = \sum_{d\in S} E_d^{\text{shared}} + \sum_{u=1}^{N}\sum_{d\in L} E_{d,u}^{\text{local}}
\]

Trong đó:

- **E_total:** Tổng nỗ lực triển khai tính bằng PD.
- **E_shared:** Công việc làm một lần ở cấp giải pháp chung, bao gồm phần quản trị chung nếu đã phân bổ tại đây.
- **E_local:** Công việc riêng theo deliverable tại đơn vị **u**.
- **N:** Số đơn vị thực sự nằm trong phạm vi rollout; đơn vị có thể là pháp nhân, nhà máy, kho hoặc chi nhánh, cần quy định nhất quán.

Đối với một deliverable chưa có ước lượng trực tiếp, có thể dùng khối lượng tham chiếu và hệ số:

\[
E_{d,u} \approx E_{d}^{\text{reference}}\times K_{d,u}^{\text{complexity}}\times K_{d,u}^{\text{reuse}}
\]

Ví dụ, **20 PD** cho một giao diện ở mức trung bình; giao diện đơn giản có hệ số **0,75** thì ước lượng **15 PD**, trong khi giao diện phức tạp có hệ số **1,5** thì ước lượng **30 PD**. Đây là hệ số minh họa để học cách tính, **không phải định mức chuẩn cho mọi hệ thống ERP**.

Hệ số tái sử dụng chỉ áp dụng với phần việc thực sự có thể tái sử dụng. Không dùng hệ số giảm cho việc bắt buộc làm tại từng đơn vị như đối soát dữ liệu và xác nhận UAT. Trường hợp đã ước lượng trực tiếp phần phát sinh của từng đơn vị thì **không nhân thêm hệ số complexity hoặc reuse lần nữa**.

### 3.2. Ước lượng từng đầu việc

Một chuỗi thao tác phù hợp:

1. Chốt phạm vi deliverable và cách nghiệm thu; phân rã đến gói công việc đủ nhỏ để chuyên gia có thể ước lượng.
2. Ghi khối lượng đo được: số quy trình, số biến thể, số giao diện, số tập dữ liệu, số kịch bản đầu cuối, số vai trò quyền, số đơn vị và số đợt go-live.
3. Lấy số giờ/PD từ dự án tương tự đã hoàn thành nếu có; chuẩn hóa khác biệt phạm vi, vai trò, năng suất và công cụ. Nếu chưa có lịch sử, tổ chức ước lượng độc lập từ các vai trò nghiệp vụ, kỹ thuật và triển khai rồi đối chiếu giả định.
4. Chấm mức độ phức tạp cho **từng gói việc**, điều chỉnh khối lượng phù hợp, bổ sung công việc xử lý ngoại lệ, họp phê duyệt, kiểm thử lại và đối soát.
5. Tách công dùng chung, công theo đơn vị, công theo đợt; xác định phụ thuộc giữa các deliverable.
6. Cộng tổng theo **deliverable × vai trò × đơn vị**; rà soát hạng mục thiếu, phần đếm trùng và trách nhiệm giữa doanh nghiệp với nhà cung cấp.
7. Đánh giá rủi ro, lập khoảng ước lượng và chuyển PD thành lịch triển khai, ngân sách.

### 3.3. Mẫu bảng ước lượng chi tiết

| Mã việc | Đầu ra và điều kiện hoàn thành | Đơn vị áp dụng | Khối lượng | Độ phức tạp | Effort (PD) | Vai trò chính | Cơ sở ước lượng |
|---|---|---|---|---|---:|---|---|
| D03-I01 | Kết nối nhập sao kê được thử thành công và thử lỗi | Dùng chung | 1 giao diện | Thấp | 15 | Integration | Connector chuẩn, ánh xạ ít |
| D03-I02 | Đồng bộ danh mục nhân sự được đối soát | Dùng chung | 1 giao diện | Thấp | 15 | Integration, BA | API một chiều, mẫu dữ liệu ổn |
| D03-I03 | Giao diện hóa đơn điện tử xử lý cả gửi lại và đối soát | Dùng chung | 1 giao diện | Cao | 30 | Integration, QA | Nhiều trạng thái, ngoại lệ và yêu cầu truy vết |
| D04-U03 | Dữ liệu chi nhánh B được làm sạch, tải và đối soát | Chi nhánh B | 1 bộ dữ liệu | Trung bình | 10 | Data, chủ dữ liệu | Có bộ ánh xạ chung, cần rà soát dữ liệu riêng |

Ba giao diện đầu tiên có **15 + 15 + 30 = 60 PD**. Dòng D04-U03 thuộc phần rollout riêng và **không được cộng lại vào 60 PD của tích hợp**.

## 4. Xác định độ phức tạp có căn cứ

Độ phức tạp nên dựa trên yếu tố gây tăng nỗ lực, không chỉ gắn nhãn “dễ/vừa/khó” theo cảm tính. Các chiều thường tạo khác biệt trong ERP:

| Chiều đánh giá | Thấp | Trung bình | Cao |
|---|---|---|---|
| Quy trình và fit–gap | Quy trình tương đối chuẩn | Có ngoại lệ/phê duyệt riêng | Nhiều biến thể liên phòng ban hoặc yêu cầu thay đổi lớn |
| Tích hợp | Connector chuẩn, một chiều | Ánh xạ và xử lý lỗi bổ sung | Hai chiều, nhiều trạng thái, retry, đối soát chặt |
| Dữ liệu | Nguồn rõ, dữ liệu tương đối sạch | Nhiều nguồn hoặc tỷ lệ sai cần làm sạch | Trùng/lệch mã lớn, dữ liệu lịch sử và số dư khó đối soát |
| Kiểm soát và phân quyền | Vai trò chuẩn, ít xung đột | Nhiều cấp phê duyệt | Ma trận SoD và kiểm toán phức tạp, nhiều ngoại lệ |
| Thay đổi tổ chức | Ít đơn vị, quy trình đồng nhất | Một số nhóm phải thay đổi cách làm | Quy trình địa phương khác nhau, nhiều người dùng cần chuyển đổi |

Có thể chấm mỗi chiều từ **1 đến 3**, tổng trên 5 chiều là **5–15**. Một quy ước **minh họa**:

| Tổng điểm | Nhóm | Hệ số tham khảo trên effort trung bình |
|---|---|---:|
| 5–7 | Thấp | 0,75 |
| 8–11 | Trung bình | 1,00 |
| 12–15 | Cao | 1,50 |

Ví dụ giao diện hóa đơn điện tử được chuyên gia chấm **3 + 3 + 2 + 3 + 2 = 13/15**, nên chọn mức cao. Nếu effort tham chiếu mức trung bình là **20 PD**, ước lượng ban đầu là **30 PD**.

**Quy tắc sử dụng:** Không áp một hệ số cho toàn dự án chỉ vì có một hệ thống tích hợp khó. Với chuyển đổi dữ liệu, cần trọng số cao hơn cho chất lượng và đối soát; với đào tạo, cần chú ý số người dùng và biến thể quy trình. Điểm số và hệ số phải được hiệu chỉnh bằng dữ liệu dự án cũ hoặc rà soát chuyên gia. Nếu một hạng mục thay đổi phạm vi đáng kể, nên phân rã thêm thay vì chỉ tăng hệ số.

### 4.1. Các yếu tố thường bị bỏ qua

- **Fit–gap:** Không chỉ tính workshop; cần công khảo sát ngoại lệ, thống nhất thay đổi quy trình và phê duyệt thiết kế.
- **Tích hợp:** Không chỉ xây API; còn xác thực, thử tải, mapping, cơ chế gửi lại, đối soát và xác định đầu mối xử lý lỗi.
- **Dữ liệu:** Cần người nghiệp vụ làm sạch, xác nhận quyền sở hữu dữ liệu, nhiều lượt tải thử và báo cáo chênh lệch.
- **Kiểm thử:** Cần tạo ca thử đủ luồng liên phòng ban, dữ liệu thử, sửa lỗi và chạy lại; phụ thuộc vào tính sẵn sàng của người nghiệp vụ.
- **Phân quyền:** Phải xây/kiểm tra vai trò, ma trận phân tách nhiệm vụ và các kiểm soát bù trừ; số lượng vai trò không phản ánh hết số xung đột.
- **Cutover:** Tính diễn tập, thời gian khóa giao dịch, sao lưu, phương án quay lại, trực hỗ trợ và kiểm tra sau go-live.
- **Phối hợp:** Thời gian chờ phê duyệt, lịch người dùng chủ chốt, thay đổi yêu cầu và năng lực nhà cung cấp tác động mạnh đến lịch dù không làm tăng tương ứng số PD.

## 5. Quy mô số lượng đơn vị: không nhân máy móc theo N

Trước khi đếm, phải thống nhất “đơn vị” nghĩa là gì. **Một pháp nhân** có thể có nhiều kho và nhiều chi nhánh, một chi nhánh có thể dùng chung tenant ERP và hạ tầng nhưng cần riêng dữ liệu, người dùng và lịch cutover. Việc nhân số pháp nhân vào mọi đầu việc thường sai.

### 5.1. Phân nhóm đơn vị trước khi tính

| Nhóm | Đặc điểm | Tác động lên effort |
|---|---|---|
| **Pilot** | Đơn vị đầu tiên thử mẫu cấu hình, dữ liệu và quy trình | Nhiều công kiểm tra và điều chỉnh, huấn luyện người dùng chủ chốt, xác nhận mẫu dùng lại |
| **Rollout chuẩn** | Quy trình gần mẫu chung, dữ liệu và quyền tương đối đồng nhất | Tái sử dụng phần lớn thiết kế, nhưng vẫn phải tải/đối soát dữ liệu, UAT và cutover tại đơn vị |
| **Rollout có biến thể** | Thuế/quy định, quy trình, dữ liệu, kho, báo cáo hoặc tích hợp khác mẫu | Cần thêm fit–gap, cấu hình/kiểm thử địa phương, làm sạch và hỗ trợ |
| **Triển khai theo wave** | Nhiều đơn vị go-live cùng một giai đoạn | Có thể giảm một số chi phí điều phối, nhưng tăng tải hỗ trợ và rủi ro tranh chấp chuyên gia |

Một công thức gần đúng cho gói công việc theo đơn vị:

\[
E_{\text{rollout}} = E_{\text{pilot}}+\sum_{u\in\text{standard}}E_{\text{standard},u}+\sum_{u\in\text{variant}}E_{\text{variant},u}
\]

Không dùng công thức này để đếm lại các gói shared đã nằm ở phần giải pháp chung. Đơn vị nào không có một loại nghiệp vụ thì loại bỏ **đúng gói việc không áp dụng**, không xóa mặc định toàn bộ khâu kiểm thử hoặc đối soát.

### 5.2. Hiệu ứng quy mô và giới hạn tái sử dụng

Khi số đơn vị tăng từ 2 lên 10, một số chi phí giải pháp chung được phân bổ trên nhiều đơn vị, làm chi phí bình quân có thể giảm. Nhưng chi phí biến đổi theo đơn vị vẫn tồn tại; thậm chí tăng nhanh hơn tỷ lệ tuyến tính nếu nhiều wave chạy song song, đội dữ liệu thiếu người, đơn vị khác múi giờ hoặc các biến thể quy trình phát sinh tích hợp mới.

Do đó nên lập **ma trận phân hệ × đơn vị × biến thể × đợt**. Ví dụ hai kho cùng một chi nhánh dùng chung quy trình nhưng có dữ liệu hàng hóa và cutover riêng; không thể giả định rằng một lượt tải dữ liệu là đủ cho cả hai kho.

## 6. Ví dụ tính từ deliverable đến tổng người-ngày

Giả sử một doanh nghiệp phân phối triển khai các phân hệ **mua hàng, bán hàng, kho và tài chính–kế toán** cho **4 đơn vị**: trụ sở làm pilot (U1), hai chi nhánh có quy trình chuẩn (U2, U3) và một chi nhánh có quy trình kho đặc thù (U4). Có **3 giao diện dùng chung**, gồm hai giao diện tương đối chuẩn và một giao diện hóa đơn điện tử phức tạp. Những số liệu dưới đây là **giả định học tập**; các dự án thực tế phải định mức từ khảo sát và năng lực nguồn lực riêng.

### 6.1. Phần giải pháp dùng chung

| Mã | Deliverable dùng chung | Effort (PD) | Phạm vi giải thích |
|---|---|---:|---|
| G1 | Khảo sát, fit–gap, thiết kế quy trình mục tiêu | 40 | Mẫu quy trình chung và xác nhận thiết kế |
| G2 | Cấu hình phân hệ, vai trò và kiểm soát chung | 65 | Template triển khai và các xử lý cấu hình dùng chung |
| G3 | Xây dựng, kiểm thử và tài liệu hóa 3 tích hợp | 60 | Hai giao diện 15 PD; một giao diện 30 PD |
| G4 | Bộ mapping và công cụ chuyển đổi dữ liệu chung | 35 | Quy tắc chuẩn, tải thử, script và mẫu đối soát |
| G5 | Bộ kịch bản kiểm thử tích hợp/UAT mẫu và kiểm tra giải pháp | 40 | Kịch bản đầu cuối dùng chung và thử nghiệm lõi |
| G6 | Khung cutover, khôi phục, phương án hỗ trợ chung | 25 | Runbook chung, hỗ trợ và bàn giao kỹ thuật |
| G7 | Quản lý dự án, điều phối và kiểm soát chất lượng chung | 35 | Điều phối, báo cáo, kiểm soát thay đổi toàn dự án |
| **Tổng G** | **Phần dùng chung** | **300** | **Chỉ đếm một lần** |

### 6.2. Công việc riêng theo đơn vị

Các đầu việc bên dưới **bổ sung** cho template chung. Đặc biệt, UAT địa phương xác nhận dữ liệu, vai trò và ngoại lệ của đơn vị; khác với thiết kế và kiểm thử bộ kịch bản lõi tại G5.

| Đơn vị | Fit–gap/cấu hình địa phương | Làm sạch, tải, đối soát dữ liệu | UAT và đào tạo địa phương | Cutover và hỗ trợ ban đầu | Tổng (PD) |
|---|---:|---:|---:|---:|---:|
| U1 – Trụ sở pilot | 12 | 16 | 15 | 10 | **53** |
| U2 – Chi nhánh chuẩn A | 6 | 10 | 9 | 7 | **32** |
| U3 – Chi nhánh chuẩn B | 6 | 10 | 9 | 7 | **32** |
| U4 – Chi nhánh biến thể | 12 | 18 | 14 | 12 | **56** |
| **Tổng L** | **36** | **54** | **47** | **36** | **173** |

U1 cao hơn một chi nhánh chuẩn vì là nơi thử, điều chỉnh và xác nhận mẫu trước khi nhân rộng. U4 cao hơn do dữ liệu kho và quy trình riêng. Việc tăng effort ở U4 được thể hiện bằng **từng dòng công việc phát sinh**, thay vì nhân một hệ số lớn cho cả dự án.

Kết quả ước lượng:

\[
E_{\text{total}} = E_{\text{shared}} + E_{\text{local}} = 300 + 173 = \boxed{473\ \text{PD}}
\]

**Kiểm tra chồng lấn:** G4 tính thiết kế mapping, script và quy tắc dùng chung; cột dữ liệu U1–U4 tính làm sạch, tải và đối soát thực tế của từng đơn vị. G6 tính runbook chung; cột cutover U1–U4 tính diễn tập, chuyển đổi và trực hỗ trợ của từng địa điểm. Cần ghi rõ ranh giới này trong WBS để tránh nhà cung cấp và nội bộ cùng tính một phần việc.

### 6.3. Điều gì xảy ra khi thêm đơn vị?

Giả sử mở rộng thêm **2 chi nhánh chuẩn**, cùng template và không phát sinh giao diện hoặc thay đổi quy trình. Effort rollout tăng **2 × 32 = 64 PD**; tổng thành **537 PD**. Đây là ước lượng *incremental*: không cộng lại 300 PD phần thiết kế dùng chung.

Nếu một chi nhánh mới có pháp nhân riêng, khác chính sách thuế, dữ liệu không theo chuẩn hoặc yêu cầu một giao diện mới, phải lập thêm các deliverable tương ứng. Không thể mặc định mỗi đơn vị mới luôn bằng 32 PD.

## 7. Chuyển effort thành nguồn lực, lịch và ngân sách

### 7.1. Cơ cấu nhân sự theo vai trò

**PD là effort, không phải số ngày lịch.** Hai người cùng làm 20 PD có thể hoàn thành một gói công việc nhanh hơn một người, nhưng chỉ khi các phần việc có thể làm song song và các phê duyệt/kiểm thử không tạo nút thắt.

Giả sử phân bổ tổng **473 PD** vào các vai trò như sau:

| Vai trò | Effort (PD) | Đơn giá quy đổi (triệu VND/PD) | Thành tiền (triệu VND) |
|---|---:|---:|---:|
| Quản lý dự án | 55 | 5,0 | 275,0 |
| Phân tích nghiệp vụ/chủ quy trình hỗ trợ triển khai | 105 | 3,5 | 367,5 |
| Tư vấn chức năng và cấu hình ERP | 125 | 4,0 | 500,0 |
| Phát triển/tích hợp kỹ thuật | 95 | 4,5 | 427,5 |
| Dữ liệu và đối soát | 55 | 3,5 | 192,5 |
| Kiểm thử, đào tạo và hỗ trợ sử dụng | 38 | 2,5 | 95,0 |
| **Tổng chi phí công** | **473** | | **1.857,5** |

Các đơn giá trên là **giả định minh họa đã quy đổi đầy đủ chi phí lao động** của cả nhân sự nội bộ và nhân sự thuê ngoài theo từng vai trò; chúng không phải báo giá thị trường. Nếu doanh nghiệp tính riêng chi phí nội bộ và hợp đồng nhà cung cấp, phải tách 2 dòng và **không cộng lại cùng một PD**. Phần bảo trì/thuê bao phần mềm không nằm trong đơn giá lao động.

Nên bổ sung bảng năng lực theo tuần cho từng vai trò. Ví dụ, sự thiếu hụt người xác nhận UAT của bộ phận kế toán có thể làm chậm go-live dù tổng PD của nhóm tư vấn còn dư.

### 7.2. Từ người-ngày sang lịch làm việc

Giả sử dự án lập lịch trong **24 tuần, mỗi tuần 5 ngày**, tương đương **120 ngày làm việc**. Để làm hết 473 PD, số nhân sự toàn thời gian bình quân nếu ai cũng dành 100% thời gian cho công việc dự án sẽ là:

\[
\text{FTE trung bình lý thuyết} = \frac{473}{120} \approx 3{,}94
\]

Nếu mỗi người chỉ có **75% năng lực thực tế dành cho các việc đã ước lượng** vì còn hoạt động khác, năng lực cần bố trí là:

\[
\text{FTE cần bố trí bình quân} = \frac{473}{120\times 0{,}75} \approx 5{,}26
\]

Con số **5,26 FTE** là phép tính năng lực tổng, **không có nghĩa chỉ cần sáu người bất kỳ**: nhóm ERP, dữ liệu, tích hợp và nghiệp vụ không hoàn toàn thay thế cho nhau; lịch thực hiện và điểm cao tải có thể đòi hỏi nhiều người đồng thời. Cần cân đối năng lực theo vai trò và từng wave, kể cả phần thời gian người dùng chủ chốt được đơn vị kinh doanh giải phóng khỏi công việc thường ngày.

Ví dụ các chặng công việc có thể phụ thuộc lẫn nhau:

~~~
Khảo sát và chốt fit–gap
    ↓
Template cấu hình + thiết kế tích hợp + mapping dữ liệu
    ↓
SIT và kiểm thử liên phòng ban
    ↓
UAT, tải thử và đối soát dữ liệu pilot
    ↓
Go/no-go → Cutover U1 → Ổn định và điều chỉnh mẫu
    ↓
Rollout U2, U3 → Rollout U4 có biến thể
    ↓
Bàn giao hỗ trợ và đánh giá ổn định
~~~

Các công việc có thể chồng lấn hợp lý nhưng phụ thuộc nghiệp vụ phải được giữ. Ví dụ, đào tạo trên mẫu cấu hình chưa ổn định gây đào tạo lại; chạy UAT khi dữ liệu chưa đủ chất lượng khiến số lỗi quan sát không phản ánh đúng thực tế. Đặc biệt, thời gian chờ quyết định và đóng sổ cuối kỳ không thể rút ngắn chỉ bằng cách bổ sung nhân sự.

### 7.3. Ngân sách trực tiếp và dự phòng

Tiếp tục với cùng ví dụ và đơn vị **triệu VND**:

| Nhóm chi phí | Cách tính minh họa | Chi phí (triệu VND) |
|---|---|---:|
| Công triển khai | Theo bảng vai trò: 473 PD | 1.857,5 |
| Thuê bao ERP/cloud 12 tháng đầu | Theo gói và số lượng người dùng giả định | 360,0 |
| Công cụ, môi trường kiểm thử/chuyển đổi dữ liệu | Dự toán trực tiếp | 90,0 |
| Di chuyển, workshop và đào tạo tại đơn vị | Dự toán trực tiếp | 60,0 |
| **Tổng trực tiếp** | **1.857,5 + 360 + 90 + 60** | **2.367,5** |
| Dự phòng nỗ lực lao động | **15% × 1.857,5** | **278,6** |
| **Tổng ngân sách tham khảo** | **2.367,5 + 278,625** | **≈ 2.646,1** |

Ở đây dự phòng **15% chỉ tính trên lao động** và được làm tròn khi trình bày. Khoản này là **giả định**, không phải tỷ lệ khuyến nghị mặc định; với dự án thực, mức dự phòng phải dựa trên danh sách rủi ro, biến động yêu cầu, độ tin cậy ước lượng và chính sách ngân sách. Không nhân thêm 15% vào các khoản thuê bao hay công cụ nếu chưa đưa chúng vào phạm vi dự phòng.

Tổng tham khảo **≈ 2,646 tỷ VND** chưa xét thuế, lạm phát, chi phí vốn, gia hạn thuê bao các năm sau hoặc hạng mục ngoài phạm vi. Phải ghi rõ dự án dự toán theo góc nhìn **tiền mặt chi trả**, **chi phí kế toán** hay **tổng chi phí sở hữu (TCO)**; đây là các góc nhìn khác nhau. Nếu phí thuê bao là chi phí thường niên, dự toán ba năm phải tính các kỳ gia hạn theo hợp đồng, không coi phí của năm đầu là mua đứt vĩnh viễn.

### 7.4. Ranh giới giữa ngân sách và chi phí thực tế

Ngân sách được phê duyệt phải có **baseline theo deliverable, vai trò và thời gian**. Khi chi phí thực tế phát sinh, cần so sánh:

- **Planned effort:** PD dự tính cho từng deliverable và mốc.
- **Actual effort:** PD đã thực sự sử dụng có bằng chứng và phê duyệt.
- **Estimate to complete (ETC):** PD và chi phí ước tính còn phải chi cho phạm vi chưa xong.
- **Estimate at completion (EAC):** Chi phí đã phát sinh + ETC, theo giả định hiện tại.
- **Phần thay đổi được duyệt:** Chi phí phát sinh do tăng phạm vi, tích hợp, số đơn vị hoặc yêu cầu kiểm soát; không tự cộng vào baseline trước phê duyệt.

Ví dụ một gói migration được duyệt **35 PD**, đã dùng **20 PD** nhưng theo tình trạng dữ liệu còn phải dùng **25 PD**, vậy **EAC = 45 PD**, vượt baseline **10 PD**. Tỷ lệ “đã làm 20/35 = 57%” không đủ để kết luận sẽ hoàn thành trong 35 PD; cần dự báo phần việc còn lại.

## 8. Ước lượng bất định, rủi ro và thay đổi phạm vi

### 8.1. Khi nào cần ba điểm ước lượng?

Với deliverable biến động mạnh, ước lượng một con số dễ tạo ảo giác chắc chắn. Có thể ghi:

- **O – Optimistic:** Điều kiện thuận lợi, dữ liệu/đặc tả sẵn sàng.
- **M – Most likely:** Kịch bản có khả năng xảy ra nhất.
- **P – Pessimistic:** Có ngoại lệ hoặc trở ngại đã nhận diện.

Một công thức PERT thường dùng để tham khảo:

\[
E_{\text{PERT}} = \frac{O + 4M + P}{6}
\]

Ví dụ **một giao diện bổ sung chưa nằm trong 473 PD của tình huống trên** có O = **12 PD**, M = **18 PD**, P = **30 PD**. Khi đó:

\[
E_{\text{PERT}} = \frac{12 + 4\times18 + 30}{6} = 19\ \text{PD}
\]

Kết quả **19 PD** giúp thấy độ nhạy của ước lượng; nó **không tự bảo đảm** xác suất hoàn thành cụ thể và không nên cộng giao diện này vào baseline nếu phạm vi chưa được phê duyệt. Phương pháp cần được áp dụng nhất quán, cập nhật khi đã rõ dữ liệu và thiết kế.

### 8.2. Sổ rủi ro phục vụ dự phòng

| Rủi ro | Dấu hiệu/sự kiện kích hoạt | Ảnh hưởng khả dĩ | Hành động giảm thiểu |
|---|---|---|---|
| Dữ liệu nguồn có nhiều mã trùng, thiếu mapping | Tải thử lần đầu có nhiều bản ghi bị từ chối | Tăng PD làm sạch, dời UAT | Khảo sát mẫu sớm, giao chủ dữ liệu, tải thử nhiều vòng |
| Chủ quy trình chưa thống nhất fit–gap | Tồn nhiều yêu cầu “chờ quyết định” | Sửa cấu hình, sửa tài liệu và ca thử | Chốt biên bản và thẩm quyền quyết định theo mốc |
| Giao diện phụ thuộc đối tác chậm | Chưa có API, tài khoản hoặc môi trường thử | SIT bị chặn, tăng thời gian trực dự án | Chốt điều kiện phụ thuộc, có mock/test data, theo dõi hạn |
| Nhiều đơn vị cùng go-live thiếu key user | Không đủ người thực hiện UAT, đối soát và hỗ trợ | Kéo dài wave, tăng chi phí hỗ trợ | Lập lịch năng lực theo đơn vị, bố trí người thay thế |
| Đối soát số dư không đạt | Chênh lệch chưa giải thích tại thời điểm chốt | Chặn go-live, phải tải/kiểm lại dữ liệu | Định nghĩa ngưỡng đối soát, diễn tập, xây phương án khôi phục |

Có thể ước lượng **mức tổn thất kỳ vọng** của rủi ro khi đã có căn cứ về xác suất và chi phí: *risk exposure = xác suất × chi phí ảnh hưởng*. Tuy nhiên, các rủi ro có thể xảy ra đồng thời hoặc có tương quan; tổng giá trị kỳ vọng không thay thế hoàn toàn phần dự phòng để ứng phó với kịch bản xấu. Tránh **tính dự phòng hai lần**: nếu đã cộng phần sửa lỗi dự kiến vào từng deliverable, không tiếp tục tính nguyên phần đó như rủi ro chưa xử lý.

### 8.3. Quản trị thay đổi

Mỗi yêu cầu mới nên có phiếu đánh giá tác động theo chuỗi:

~~~
Yêu cầu thay đổi
  → Deliverable nào thay đổi?
  → Thêm/bớt bao nhiêu quy trình, giao diện, dữ liệu, đơn vị?
  → Effort theo vai trò và phụ thuộc lịch?
  → Ảnh hưởng license, môi trường, đào tạo, vận hành?
  → Ngân sách, rủi ro và ngày go-live mới?
  → Cấp có thẩm quyền phê duyệt → cập nhật baseline
~~~

**Ví dụ mở rộng phạm vi:** Hai chi nhánh chuẩn tăng thêm **64 PD** như mục 6.3. Giả sử suất lao động bình quân biên cho hai chi nhánh này là **4,0 triệu VND/PD**, phát sinh **256 triệu VND** công triển khai. Nếu mỗi chi nhánh thêm 10 tài khoản và nhà cung cấp tính **0,8 triệu VND/người dùng/năm**, phí thuê bao năm đầu tăng **16 triệu VND**. Đi lại/đào tạo tăng **8 triệu VND/chi nhánh**, tức **16 triệu VND**. Tổng thay đổi **288 triệu VND trước dự phòng**. Nếu dự án vẫn áp dụng mức dự phòng giả định 15% **chỉ trên 256 triệu VND chi phí công mới**, phần bổ sung là **38,4 triệu VND**, ngân sách tăng **326,4 triệu VND**. Những giá này chỉ để minh họa phép tính và **chưa xem xét việc tăng số wave làm thay đổi lịch**.

## 9. Phân bổ trách nhiệm và kiểm tra chất lượng ước lượng

Ước lượng ERP cần có cả phía triển khai và các chủ nghiệp vụ. Đội kỹ thuật có thể ước lượng việc xây giao diện, nhưng chỉ bộ phận dữ liệu/kinh doanh mới đủ bối cảnh để xác nhận công làm sạch và đối soát thực tế.

| Người/nhóm | Phần ước lượng phải xác nhận | Rủi ro nếu vắng mặt |
|---|---|---|
| Nhà tài trợ, PMO, tài chính dự án | Phạm vi, baseline, nguồn kinh phí, mức dự phòng và thẩm quyền duyệt thay đổi | Ngân sách không có chủ sở hữu, thay đổi không kiểm soát |
| Chủ quy trình, key user | Độ đa dạng quy trình, lịch UAT/đào tạo, chấp nhận nghiệp vụ | Bỏ sót công và thời gian chờ người dùng |
| Đội tư vấn chức năng ERP | Cấu hình chuẩn, fit–gap, thiết kế vai trò và ca kiểm thử | Định mức thấp cho ngoại lệ nghiệp vụ |
| Tích hợp/CNTT | Giao diện, bảo mật, môi trường, hiệu năng và xử lý lỗi | Không tính phụ thuộc và công kiểm thử đầu cuối |
| Chủ dữ liệu và đội migration | Tập dữ liệu, chất lượng, mapping, tải thử và đối soát | Dồn lỗi dữ liệu về cuối dự án |
| Quản lý đơn vị rollout | Số địa điểm, ca trực, lịch chuyển đổi, nguồn lực địa phương | Không đủ người khi triển khai nhiều wave |
| Mua sắm/đầu mối nhà cung cấp | Phí thuê bao, bản quyền, điều khoản hỗ trợ và phát sinh | Nhầm phí một lần với phí định kỳ |

### Checklist duyệt baseline

1. Mỗi dòng dự toán có deliverable, tiêu chí hoàn thành và chủ sở hữu rõ ràng.
2. Có ma trận **phân hệ × đơn vị × biến thể × wave**; số liệu không nhân máy móc theo pháp nhân hoặc chi nhánh.
3. Công dùng chung, công theo đơn vị và công theo giao diện/báo cáo được phân biệt; không đếm trùng.
4. Hạng mục dữ liệu, phân quyền, SIT/UAT, đào tạo, cutover, hypercare và quản trị dự án đều được đánh giá.
5. Độ phức tạp và hệ số tái sử dụng có căn cứ; những giả định còn mở được ghi nhận.
6. Effort theo vai trò cân đối với lịch, ngày sẵn sàng của người dùng và các phụ thuộc quan trọng.
7. Đơn giá ghi rõ nội bộ/thuê ngoài, kỳ thuê bao, tiền tệ, thuế và các khoản bị loại trừ.
8. Dự phòng gắn với phạm vi và rủi ro; không cộng trùng với công xử lý đã nằm trong từng gói.
9. Có cách cập nhật ETC/EAC và thủ tục thay đổi ngân sách khi dữ kiện khác baseline.
10. Chủ dự án, tài chính, nghiệp vụ và đầu mối kỹ thuật đã rà soát số liệu phù hợp với thẩm quyền.

## 10. Tự kiểm tra và bài học áp dụng

**Câu hỏi 1.** Một dự án có 200 PD giải pháp dùng chung và 4 chi nhánh chuẩn, mỗi chi nhánh cần 25 PD local. Tổng effort là bao nhiêu?

**Tự đối chiếu:** **200 + 4 × 25 = 300 PD**, không phải **(200 + 25) × 4 = 900 PD**; phần shared chỉ tính một lần.

**Câu hỏi 2.** Khi khảo sát, đội dự án phát hiện một chi nhánh có thêm dữ liệu lịch sử cần làm sạch và nhiều cấp phê duyệt hơn mẫu chuẩn. Điều chỉnh ước lượng ở đâu?

**Tự đối chiếu:** Bổ sung hoặc điều chỉnh các dòng **migration, fit–gap, phân quyền và UAT** của chi nhánh đó, xác định thêm người nghiệp vụ và ngày cần có. Không mặc định nhân hệ số cao vào toàn bộ ngân sách ERP.

**Câu hỏi 3.** Nhà cung cấp dự kiến chỉ cần 80 PD tích hợp nhưng chưa có môi trường thử từ đối tác, còn đội nghiệp vụ thiếu người xác nhận UAT. Tại sao chưa thể cam kết ngày go-live bằng phép chia 80 PD cho số lập trình viên?

**Tự đối chiếu:** **Nỗ lực** và **thời gian lịch** là hai đại lượng khác nhau. Phụ thuộc môi trường, chu kỳ thử lỗi, UAT, phê duyệt và lịch cutover có thể nằm trên đường găng, không tự mất đi khi tăng số lập trình viên.

**Điểm cần ghi nhớ:** Ước lượng ERP tốt bắt đầu từ **deliverable có thể nghiệm thu**, gắn **độ phức tạp với từng đầu việc**, rồi mở rộng theo **số đơn vị và mức tái sử dụng thực tế**. Sau khi tính đủ người-ngày, cần kiểm tra năng lực theo vai trò, ràng buộc lịch, chi phí định kỳ và rủi ro. Dự toán chỉ trở thành cơ sở quản trị đáng tin cậy khi phạm vi, giả định và cách cập nhật được các bên thống nhất.
