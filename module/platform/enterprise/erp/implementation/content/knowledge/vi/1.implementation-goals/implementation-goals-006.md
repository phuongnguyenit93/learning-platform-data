# Ràng buộc về ngân sách, thời gian, nguồn lực và khả năng thay đổi khi triển khai ERP

## 1. Bối cảnh và mục tiêu học tập

Triển khai ERP (Enterprise Resource Planning) là quá trình lựa chọn và cấu hình giải pháp, khảo sát khoảng cách giữa nghiệp vụ và hệ thống (*fit–gap*), tích hợp ứng dụng, thiết lập phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi sang hệ thống mới rồi hỗ trợ vận hành. Vì vậy, dự án ERP không chỉ là một dự án phần mềm: quyết định ở một bộ phận có thể ảnh hưởng tới kế toán, mua hàng, kho, bán hàng và chuỗi dữ liệu xuyên suốt doanh nghiệp.

Trong chương **Mục tiêu triển khai**, bài học này tập trung vào bốn giới hạn chi phối việc hiện thực hóa mục tiêu:

1. **Ngân sách**: doanh nghiệp có thể chi bao nhiêu, cho những khoản nào và vào thời điểm nào?
2. **Thời gian**: hệ thống phải sẵn sàng vào lúc nào, với những mốc phụ thuộc và điều kiện nghiệm thu nào?
3. **Nguồn lực**: ai thực hiện và ra quyết định, với năng lực và thời lượng thực sự có thể huy động?
4. **Khả năng thay đổi**: doanh nghiệp có thể hấp thụ bao nhiêu thay đổi về quy trình, cách làm việc và hệ thống mà vẫn vận hành ổn định?

Sau bài học, người học có thể nhận diện và lượng hóa bốn ràng buộc; xây dựng các đường cơ sở (*baseline*) hợp lý; đánh giá đánh đổi giữa phạm vi, chi phí, tiến độ và chất lượng; nhận biết khi nào phải chia đợt triển khai; và đưa ra quyết định thay đổi có bằng chứng. Trọng tâm là **đưa ERP vào vận hành đạt mục tiêu kinh doanh**, thay vì chỉ hoàn thành cấu hình kỹ thuật đúng ngày.

## 2. Bốn ràng buộc tác động lẫn nhau như thế nào?

Một dự án ERP có thể đạt ngày *go-live* nhưng không được coi là thành công nếu dữ liệu tồn kho sai, phân quyền thiếu kiểm soát hoặc người dùng không thực hiện được quy trình. Phạm vi và chất lượng nghiệm thu là những điều kiện phải được quản trị cùng bốn ràng buộc nói trên.

| Ràng buộc | Biểu hiện thường gặp trong ERP | Câu hỏi kiểm soát |
| --- | --- | --- |
| Ngân sách | Vượt chi phí tư vấn, tích hợp, làm sạch dữ liệu, bản quyền, đào tạo hoặc hỗ trợ sau chuyển đổi | Chi phí cam kết và dự báo hoàn tất có còn nằm trong hạn mức được duyệt? |
| Thời gian | Mốc kiểm thử tích hợp, diễn tập chuyển đổi hoặc đối soát dữ liệu trễ | Những phụ thuộc nào đang đe dọa ngày go-live và thời gian vận hành thử? |
| Nguồn lực | Chuyên gia nghiệp vụ (SME) bận vận hành thường ngày, thiếu người ra quyết định về quy trình hoặc dữ liệu | Người được phân công có đủ thời gian, thẩm quyền và kỹ năng vào đúng giai đoạn cần thiết? |
| Khả năng thay đổi | Nhân viên không theo quy trình mới, yêu cầu tùy biến tăng liên tục, bộ phận kinh doanh quá tải bởi nhiều sáng kiến | Tổ chức có sẵn sàng áp dụng cách làm mới và duy trì kết quả sau go-live? |

Ví dụ: rút ngắn tiến độ từ 32 xuống 24 tuần có thể đòi hỏi tăng nhân sự và chi phí; tuy nhiên, bổ sung lập trình viên không tự động rút ngắn thời gian để người dùng kiểm thử quy trình, đối soát số dư hoặc học cách vận hành. Cắt bớt thời gian kiểm thử để giữ ngày bàn giao làm tăng rủi ro lỗi trên hệ thống thật. Ngược lại, giữ chặt ngân sách bằng cách không bố trí SME có thể khiến nhà cung cấp cấu hình sai nghiệp vụ, kéo dài vòng sửa lỗi và làm tổng chi phí cuối cùng cao hơn.

**Nguyên tắc:** mỗi thay đổi quan trọng cần được đánh giá đồng thời theo **phạm vi – giá trị kinh doanh – chi phí – tiến độ – nguồn lực – chất lượng/rủi ro – mức sẵn sàng thay đổi**. Khi một giới hạn là bất khả thương lượng, ban điều hành phải chủ động điều chỉnh phần có thể thay đổi, chẳng hạn chia phạm vi thành các đợt triển khai.

## 3. Ràng buộc ngân sách: nhìn đủ chi phí vòng đời

### 3.1. Xác định phạm vi chi phí

Ngân sách triển khai ERP không chỉ gồm phí mua phần mềm và hợp đồng với đơn vị triển khai. Tùy hình thức triển khai, cần xem xét:

| Nhóm chi phí | Nội dung cần dự toán | Rủi ro nếu bỏ sót |
| --- | --- | --- |
| Giải pháp và hạ tầng | Bản quyền/thuê bao, môi trường kiểm thử, hosting, bảo mật, lưu trữ | Phát sinh phí theo số người dùng, môi trường hoặc mức sử dụng |
| Tư vấn và cấu hình | Khảo sát fit–gap, thiết kế quy trình, cấu hình, phát triển phần mở rộng | Phình phạm vi do yêu cầu tùy biến không được chốt |
| Tích hợp và phân quyền | API, đồng bộ với ngân hàng/POS/WMS/CRM, vai trò và nguyên tắc tách biệt nhiệm vụ | Tích hợp phức tạp, sai quyền phê duyệt hoặc phát sinh giải pháp trung gian |
| Dữ liệu | Trích xuất, làm sạch, ánh xạ, chuyển đổi, chạy thử và đối soát | Dữ liệu thiếu chất lượng gây lặp lại nhiều vòng di chuyển |
| Kiểm thử và chuyển đổi | SIT, UAT, kiểm thử hiệu năng nếu cần, diễn tập cutover, kế hoạch quay lui | Tốn công sửa lỗi sát ngày go-live, kéo dài chạy song song |
| Con người và vận hành | Thời gian SME nội bộ, đào tạo, truyền thông, hỗ trợ sau go-live, bảo trì | Chỉ tính tiền nhà cung cấp mà không tính năng lực nội bộ hoặc chi phí ổn định hệ thống |

Nên phân biệt **chi phí triển khai một lần**, **chi phí vận hành định kỳ** và **chi phí nội bộ quy đổi**. Một số khoản nội bộ không làm phát sinh hóa đơn mới nhưng vẫn là chi phí cơ hội: chuyên viên kế toán tham gia UAT trong mùa khóa sổ sẽ giảm thời gian dành cho công việc thường ngày. Tính **tổng chi phí sở hữu (TCO)** trên kỳ phù hợp, ví dụ 3–5 năm, để tránh chọn giải pháp có chi phí ban đầu thấp nhưng chi phí duy trì, nâng cấp hoặc tùy biến cao.

### 3.2. Thiết lập đường cơ sở và dự phòng

Ngân sách cần được phân rã theo gói công việc, người chịu trách nhiệm và kỳ chi. Các khái niệm nên tách rõ:

- **Dự toán đường cơ sở:** chi phí cho phạm vi đã được phê duyệt, gồm những khoản dự kiến rõ ràng.
- **Dự phòng rủi ro (*contingency*):** khoản dành cho rủi ro đã nhận diện và được quản lý theo quy tắc giải ngân.
- **Hạn mức phê duyệt:** tổng số tiền tối đa cấp có thẩm quyền cho phép chi, có thể bao gồm dự phòng hoặc khoản dự trữ quản lý tùy quy chế của doanh nghiệp.
- **Dự báo chi phí khi hoàn tất (*estimate at completion – EAC*):** chi phí thực tế đã phát sinh cộng ước lượng chi phí còn lại, cập nhật theo tiến độ và yêu cầu mới.

Không coi khoản dự phòng là “ngân sách miễn phí” để thêm chức năng tùy ý. Khi đề nghị thay đổi phạm vi, phải đánh giá lại chi phí, tác động tới tiến độ và người chịu trách nhiệm phê duyệt.

Một bảng theo dõi tối thiểu nên có: ngân sách phê duyệt, chi phí đã cam kết, thực chi, dự báo phần còn lại, dự phòng đã dùng, chênh lệch so với hạn mức và nguyên nhân. Với hợp đồng thanh toán theo mốc, cần gắn thanh toán với bằng chứng nghiệm thu, tránh trường hợp tiền đã giải ngân trong khi tích hợp hoặc dữ liệu chưa được chấp nhận.

### 3.3. Quyết định tối ưu chi phí

Các biện pháp hợp lý gồm ưu tiên chức năng nghiệp vụ bắt buộc, sử dụng quy trình chuẩn của ERP khi đáp ứng kiểm soát nội bộ, tiêu chuẩn hóa danh mục dữ liệu trước khi chuyển đổi và đặt tiêu chí hoàn thành rõ cho mỗi tích hợp. Đừng cắt các hoạt động kiểm soát thiết yếu như đối soát số dư, phân quyền phê duyệt, UAT liên phòng ban hay kế hoạch khôi phục chỉ vì ngân sách căng thẳng. Nếu vượt hạn mức, phải trình bày lựa chọn cụ thể: loại bỏ tính năng giá trị thấp, chuyển sang đợt sau, thương lượng phạm vi hợp đồng hoặc xin phê duyệt bổ sung.

## 4. Ràng buộc thời gian: quản lý phụ thuộc và điểm quyết định

### 4.1. Phân biệt ngày cam kết và tiến độ có cơ sở

Ngày go-live có thể gắn với kỳ tài chính, mùa kinh doanh, thời hạn hợp đồng hệ thống cũ hoặc yêu cầu pháp lý. Vì vậy phải làm rõ **ngày có thể thương lượng**, **ngày bắt buộc** và **hệ quả nếu trễ**. Tiến độ dự án cần phản ánh thời gian thực tế cho việc ra quyết định, chuẩn bị dữ liệu và xác nhận của người dùng, chứ không chỉ số ngày nhà cung cấp cần để cấu hình.

Một lịch triển khai tiêu biểu có các luồng công việc liên quan:

```mermaid
flowchart TD
    A[Chốt mục tiêu, phạm vi và chủ sở hữu] --> B[Khảo sát fit-gap và thiết kế]
    B --> C[Cấu hình ERP, tích hợp và phân quyền]
    B --> D[Làm sạch và ánh xạ dữ liệu]
    C --> E[Kiểm thử tích hợp SIT]
    D --> E
    E --> F[UAT liên phòng ban và xử lý lỗi]
    F --> G[Diễn tập di chuyển dữ liệu và cutover]
    G --> H{Đạt điều kiện go/no-go?}
    H -->|Đạt| I[Go-live]
    H -->|Chưa đạt| J[Khắc phục, diễn tập lại hoặc điều chỉnh mốc]
    J --> H
    I --> K[Hypercare và bàn giao vận hành]
```

Đây là sơ đồ phụ thuộc khái niệm, không bắt buộc tất cả công việc chạy tuần tự. Ví dụ, làm sạch dữ liệu có thể bắt đầu ngay khi khảo sát và diễn tập nhiều vòng trước UAT. Tuy nhiên, không thể xác nhận hệ thống sẵn sàng nếu chưa có kết quả kiểm thử và đối soát dữ liệu phù hợp.

### 4.2. Lập kế hoạch theo mốc có tiêu chí hoàn thành

Các mốc quản trị ERP nên gắn với bằng chứng đo được:

| Mốc | Điều kiện để xác nhận hoàn thành |
| --- | --- |
| Chốt fit–gap và thiết kế | Quy trình mục tiêu, các ngoại lệ, chủ dữ liệu và quyết định tùy biến đã được phê duyệt |
| Sẵn sàng SIT | Tích hợp, vai trò người dùng, bộ dữ liệu thử và kịch bản kiểm thử đủ điều kiện |
| Kết thúc SIT | Luồng giao dịch chính chạy được qua các hệ thống; lỗi nghiêm trọng được xử lý hoặc có phương án chấp thuận rõ |
| Kết thúc UAT | Đại diện các bộ phận ký xác nhận theo tiêu chí; có danh sách lỗi còn lại và người chấp nhận rủi ro |
| Sẵn sàng cutover | Dữ liệu đã đối soát, có thời gian dự kiến, trách nhiệm, điểm dừng, phương án quay lui và kênh liên lạc |
| Quyết định go/no-go | Có bằng chứng đạt tiêu chí tối thiểu về nghiệp vụ, dữ liệu, kiểm soát, hỗ trợ người dùng và vận hành |
| Kết thúc hypercare | Sự cố được xử lý theo ngưỡng thống nhất; đội vận hành nhận đủ tài liệu, quyền và quy trình hỗ trợ |

Đường găng (*critical path*) là chuỗi công việc mà sự chậm trễ của nó có thể đẩy lùi mốc đích nếu không có phần đệm. Với ERP, điểm nghẽn đường găng thường là quyết định nghiệp vụ, giao diện tích hợp, chất lượng dữ liệu và khả năng tham gia UAT của các phòng ban. Theo dõi cả những phụ thuộc ngoài đội dự án như đối tác ngân hàng, đơn vị vận hành kho hoặc nhà cung cấp hệ thống cũ.

### 4.3. Ứng phó khi tiến độ bị đe dọa

Trước khi bổ sung người hoặc tăng giờ làm, cần xác định hạng mục nào thật sự nằm trên đường găng, liệu có thể làm song song an toàn hay không và ràng buộc từ phía khách hàng. Nếu ngày go-live không thể lùi, phương án thường bền vững hơn là **giảm phạm vi của đợt đầu theo giá trị và tính phụ thuộc**, đưa các báo cáo nâng cao hoặc tự động hóa không thiết yếu sang đợt sau. Những gì bắt buộc để lập hóa đơn, ghi nhận kế toán, kiểm soát hàng tồn hoặc đáp ứng pháp luật vẫn phải đạt điều kiện nghiệm thu tương ứng.

## 5. Ràng buộc nguồn lực: năng lực hữu dụng quan trọng hơn số lượng người

### 5.1. Nhận diện đúng người và vai trò

Một dự án ERP thường cần **nhà bảo trợ điều hành** để tháo gỡ xung đột, **chủ quy trình** để quyết định nghiệp vụ, **SME** để mô tả ngoại lệ và kiểm thử, **đội IT/kiến trúc** cho tích hợp và an toàn, **chủ dữ liệu** cho làm sạch và đối soát, **đơn vị triển khai** cho cấu hình và chuyển giao, cùng **đầu mối quản trị thay đổi** phụ trách truyền thông, đào tạo và mức độ tiếp nhận. Phải chỉ rõ người **phê duyệt cuối cùng** cho từng quyết định; tham gia họp không đồng nghĩa có thẩm quyền ký duyệt.

| Công việc | Người chịu trách nhiệm quyết định/đầu ra | Người cần tham gia trực tiếp |
| --- | --- | --- |
| Phê duyệt quy trình đích | Chủ quy trình nghiệp vụ | SME, tư vấn triển khai, kiểm soát nội bộ |
| Xác nhận danh mục và số dư đầu kỳ | Chủ dữ liệu hoặc chủ bộ phận được phân quyền | Kế toán, kho, nhóm di chuyển dữ liệu |
| Thiết kế phân quyền | Chủ quy trình và bộ phận kiểm soát có thẩm quyền | IT bảo mật, tư vấn ERP, người dùng đại diện |
| Nghiệm thu UAT | Chủ nghiệp vụ được ủy quyền | Key user các phòng ban, QA, đội triển khai |
| Quyết định go/no-go | Ban chỉ đạo theo cơ chế phê duyệt | Chủ nghiệp vụ, IT, dữ liệu, vận hành, đơn vị triển khai |

Đây là gợi ý phân quyền trách nhiệm; doanh nghiệp cần cụ thể hóa thành ma trận RACI (Responsible, Accountable, Consulted, Informed), không giao hai người cùng là người chịu trách nhiệm cuối cùng cho một quyết định đơn nhất nếu không có cơ chế phân xử.

### 5.2. Đo công suất thực tế bằng FTE

**FTE (Full-Time Equivalent)** là tỷ lệ thời gian tương đương một người làm toàn thời gian. Nếu một SME có thể dành 40% thời gian cho dự án trong 10 tuần thì công suất lý thuyết là `0,4 × 10 = 4 người-tuần`. Với nhiều người:

\[
\text{Năng lực khả dụng (người-tuần)} = \sum_i (\text{số tuần}_i \times \text{FTE khả dụng}_i)
\]

Năng lực này chỉ là ước lượng ban đầu. Phải điều chỉnh vì kỳ khóa sổ, ngày nghỉ, kỹ năng chuyên môn và việc một quyết định không thể chia đều cho nhiều người. Không thể lấy tổng 80 người-tuần rồi kết luận luôn đủ nếu phần lớn công việc UAT tập trung trong hai tuần hoặc chỉ một chuyên gia có quyền xác nhận quy tắc tính giá vốn.

Để kiểm soát, xây bảng nhu cầu và công suất **theo tuần, theo vai trò và theo luồng nghiệp vụ**. Cần thỏa thuận với quản lý trực tiếp việc giải phóng SME khỏi công việc thường ngày; chỉ định người thay thế nếu chuyên gia vắng mặt; chuẩn bị năng lực hỗ trợ trước ngày go-live. Với đối tác triển khai, làm rõ số lượng và cấp độ nhân sự thực sự cam kết, thời điểm huy động và cơ chế thay thế nhân sự chủ chốt.

### 5.3. Đừng dùng tăng nhân lực để che vấn đề ra quyết định

Khi tiến độ khảo sát chậm vì phòng mua hàng và tài chính chưa thống nhất quy trình phê duyệt, thêm lập trình viên không giải quyết nguyên nhân. Cần đưa quyết định lên chủ quy trình hoặc ban chỉ đạo, làm rõ tiêu chí kinh doanh và hạn chót ra quyết định. Tương tự, nếu dữ liệu mã hàng không có chủ sở hữu, phải giao trách nhiệm chuẩn hóa dữ liệu trước khi tăng số người chạy công cụ chuyển đổi.

## 6. Ràng buộc về khả năng thay đổi: hai loại thay đổi cần quản trị

### 6.1. Khả năng tiếp nhận thay đổi của tổ chức

ERP thường chuẩn hóa cách tạo yêu cầu mua hàng, phê duyệt đơn, hạch toán, kiểm kê và xem báo cáo. Một quy trình mới có thể hợp lý về kỹ thuật nhưng thất bại trong thực tế nếu người dùng chưa hiểu, chưa được đào tạo hoặc không có thời gian thực hành. **Năng lực hấp thụ thay đổi** chịu ảnh hưởng bởi khối lượng công việc hiện tại, số sáng kiến đang diễn ra, mức độ thay đổi vai trò và kỹ năng, sự tham gia của quản lý cấp trung và khả năng hỗ trợ tại hiện trường.

Các biện pháp cần bố trí thành công việc có ngân sách và người phụ trách:

- **Đánh giá tác động theo vai trò:** ai phải đổi thao tác, quyền phê duyệt, báo cáo, chỉ tiêu hoặc trách nhiệm dữ liệu?
- **Truyền thông theo mốc:** vì sao thay đổi, quy trình mới giải quyết vấn đề nào, khi nào dùng hệ thống mới và tìm hỗ trợ ở đâu?
- **Đào tạo theo nhiệm vụ:** người nhập đơn, người duyệt, kế toán và nhân viên kho được thực hành bằng kịch bản phù hợp vai trò; kiểm tra khả năng hoàn thành tác vụ thay vì chỉ đếm lượt tham dự.
- **Mạng lưới key user và hỗ trợ tại chỗ:** có đầu mối giải quyết vướng mắc của từng bộ phận, đặc biệt trong giai đoạn hypercare.
- **Đo mức tiếp nhận:** tỷ lệ giao dịch thực hiện đúng trên ERP, tỷ lệ hoàn tất tác vụ, số trường hợp làm ngoài hệ thống, sự cố theo nhóm nguyên nhân và phản hồi người dùng.

Không nên hiểu “chống đối thay đổi” chỉ là vấn đề thái độ. Người dùng có thể tránh ERP vì quyền chưa đúng, màn hình không phản ánh ngoại lệ thực tế, dữ liệu gốc sai hoặc quy trình phê duyệt gây ách tắc. Cần phân tích nguyên nhân trước khi quyết định truyền thông, đào tạo hay sửa thiết kế.

### 6.2. Kiểm soát yêu cầu thay đổi của chính dự án

Trong giai đoạn khảo sát, yêu cầu mới thường xuất hiện khi các phòng ban nhìn thấy quy trình mẫu. **Khả năng thay đổi của giải pháp** còn phụ thuộc tính cấu hình được, giới hạn bản quyền, mức độ tích hợp, khả năng nâng cấp và mức chấp nhận tùy biến của doanh nghiệp. Một yêu cầu có vẻ nhỏ trên giao diện có thể làm thay đổi dữ liệu, quyền truy cập, báo cáo và các phép thử hồi quy.

Nên sử dụng quy trình kiểm soát thay đổi sau khi chốt baseline:

1. **Ghi nhận:** mô tả yêu cầu, lý do kinh doanh, bộ phận đề xuất, mức khẩn cấp và tiêu chí chấp nhận.
2. **Phân loại:** lỗi so với phạm vi đã duyệt, yêu cầu pháp lý/bắt buộc, thay đổi để tạo giá trị mới hay mong muốn mang tính tiện ích. Lỗi phải được quản lý như lỗi, không tự động tính thành hạng mục phát sinh.
3. **Phân tích tác động:** đánh giá quy trình, dữ liệu, tích hợp, bảo mật/phân quyền, kiểm thử, đào tạo, chi phí, tiến độ và rủi ro vận hành.
4. **Đề xuất phương án:** cấu hình chuẩn, đơn giản hóa yêu cầu, phát triển thêm, thay thế giải pháp, đưa sang đợt sau hoặc từ chối có lý do.
5. **Phê duyệt theo thẩm quyền:** cấp được ủy quyền quyết định dựa trên giá trị và đánh đổi; cập nhật baseline, hợp đồng hoặc kế hoạch khi cần.
6. **Triển khai và kiểm chứng:** cập nhật tài liệu thiết kế, trường hợp kiểm thử, đào tạo và nhật ký quyết định; xác nhận tác động thực tế.

Đặc biệt cần tránh yêu cầu tùy biến “giữ nguyên mọi cách làm cũ” khi quy trình chuẩn đã đáp ứng mục tiêu kiểm soát. Mỗi tùy biến làm tăng chi phí bảo trì, kiểm thử nâng cấp và nguy cơ phụ thuộc nhà cung cấp. Ngược lại, không được ép doanh nghiệp bỏ một kiểm soát pháp lý hoặc nghiệp vụ bắt buộc chỉ để dùng tính năng chuẩn.

## 7. Ví dụ tích hợp: chọn phương án khi cả bốn ràng buộc cùng căng

*Tình huống minh họa giả định; số liệu chỉ phục vụ học tập, không phải định mức thị trường.* Một doanh nghiệp triển khai ERP cho mua hàng, kho và kế toán. Mốc go-live phải vào **cuối tuần 28** để kịp chu kỳ vận hành đã cam kết. Đội dự án còn dự kiến bốn tuần hỗ trợ tăng cường sau go-live. Trần ngân sách được duyệt là **6,00 tỷ đồng**.

### 7.1. Kiểm tra ngân sách

| Khoản mục | Dự toán (tỷ đồng) |
| --- | ---: |
| Giải pháp và môi trường hệ thống | 0,90 |
| Tư vấn, cấu hình và quản lý triển khai | 2,10 |
| Tích hợp và phân quyền | 0,80 |
| Di chuyển, làm sạch và đối soát dữ liệu | 0,45 |
| Kiểm thử, đào tạo và quản trị thay đổi | 0,55 |
| Chuẩn bị vận hành và hỗ trợ sau go-live | 0,60 |
| **Tổng đường cơ sở** | **5,40** |
| **Dự phòng còn được kiểm soát** | **0,60** |
| **Tổng hạn mức** | **6,00** |

Như vậy, `5,40 + 0,60 = 6,00 tỷ đồng`. Nhóm dự án phải theo dõi cả công việc còn lại và khả năng sử dụng dự phòng; chưa thể kết luận “còn dư 600 triệu” để thêm bất cứ tính năng nào.

### 7.2. Kiểm tra nguồn lực

Nhu cầu SME được ước lượng là **70 người-tuần** trước go-live. Do vẫn phải đảm trách vận hành hằng ngày, chỉ có **5 SME**, mỗi người được giải phóng **40%** thời gian trong **28 tuần**.

```text
Công suất hiện có = 5 × 0,40 × 28 = 56 người-tuần
Thiếu hụt         = 70 − 56 = 14 người-tuần

Nếu bổ sung 2 SME, mỗi người 25% trong 28 tuần:
Công suất bổ sung = 2 × 0,25 × 28 = 14 người-tuần
Tổng lý thuyết   = 56 + 14 = 70 người-tuần
```

Phương án bổ sung người mới **vừa đủ trên tổng số học**, nhưng chưa chứng minh đủ năng lực: cần xem người mới có đúng chuyên môn mua hàng/kho/kế toán hay không và liệu họ có mặt vào những tuần cao điểm UAT, kiểm kê và khóa sổ hay không. Nếu không huy động được, phải giảm phạm vi đợt đầu, điều chỉnh công việc thường ngày hoặc đàm phán lại lịch.

### 7.3. Đánh giá yêu cầu thay đổi

Ở tuần 14, bộ phận bán hàng đề xuất thêm một báo cáo phân tích nâng cao. Ước lượng sơ bộ: **0,35 tỷ đồng**, tăng **3 tuần** cho thiết kế, tích hợp và kiểm thử nếu đưa vào đợt đầu. Về mặt ngân sách, đề xuất có thể nằm trong mức 0,60 tỷ đồng dự phòng; nhưng về thời gian, ngày go-live sẽ có nguy cơ chuyển từ tuần 28 sang tuần 31. SME cũng đang thiếu 14 người-tuần theo kế hoạch gốc và chưa được huy động bổ sung.

| Phương án | Tác động dự kiến | Điều kiện quyết định |
| --- | --- | --- |
| Đưa báo cáo vào đợt đầu | Thêm khoảng 0,35 tỷ đồng, nguy cơ trễ 3 tuần và tăng nhu cầu kiểm thử | Chỉ phù hợp nếu giá trị thật sự bắt buộc và có quyết định điều chỉnh mốc, nguồn lực, kiểm soát rủi ro |
| Đưa báo cáo sang đợt hai | Giữ phạm vi go-live trọng yếu; xử lý yêu cầu sau khi vận hành ổn định | Có người chịu trách nhiệm, tiêu chí ưu tiên, dự toán và mốc xem xét đợt hai |
| Đơn giản hóa bằng báo cáo chuẩn sẵn có | Có thể giảm thời gian phát triển, nhưng cần kiểm chứng mức đáp ứng | Chủ nghiệp vụ xác nhận báo cáo chuẩn đủ phục vụ quyết định kinh doanh |

Nếu mốc tuần 28 thực sự bắt buộc và báo cáo mới không thiết yếu cho giao dịch hay tuân thủ, **đưa sang đợt hai** thường là lựa chọn có cơ sở hơn. Nhưng quyết định cuối cùng cần được chủ nghiệp vụ và ban chỉ đạo phê duyệt trên kết quả đánh giá tác động. Kể cả khi lùi báo cáo, vẫn phải xử lý thiếu hụt SME và đánh giá mức sẵn sàng của người dùng.

### 7.4. Chốt các điều kiện go/no-go

Trước ngày chuyển đổi, ban chỉ đạo xác định các tiêu chí như: chu trình mua hàng–nhập kho–hạch toán kiểm thử đạt; các lỗi nghiêm trọng đã xử lý hoặc có phương án vận hành được phê duyệt; số dư và danh mục được đối soát theo ngưỡng đã thống nhất; người có thẩm quyền được gán quyền đúng; key user có thể thực hiện quy trình; đội hỗ trợ, cơ chế phản ứng sự cố và phương án quay lui đã sẵn sàng. **Mốc thời gian là mục tiêu điều hành; đạt điều kiện an toàn vận hành mới là cơ sở chấp thuận go-live.**

## 8. Quy trình quản trị bốn ràng buộc xuyên suốt dự án

Nên biến các ràng buộc thành thông tin theo dõi định kỳ và quyết định có chủ sở hữu:

| Thời điểm | Công việc quản trị | Sản phẩm/bằng chứng |
| --- | --- | --- |
| Khởi động | Xác nhận mục tiêu kinh doanh, mức ưu tiên, hạn mức, ngày ràng buộc, chủ sở hữu quyết định | Project charter, phạm vi ban đầu, danh sách giả định và ràng buộc |
| Sau fit–gap | Chốt baseline chi phí, tiến độ, nguồn lực, phạm vi và nguyên tắc kiểm soát thay đổi | Kế hoạch tích hợp, dữ liệu, kiểm thử, đào tạo, RACI, sổ rủi ro |
| Mỗi chu kỳ điều hành | So sánh thực tế và dự báo với baseline, cập nhật rủi ro, phụ thuộc, mức tiếp nhận thay đổi | Dashboard chi phí/tiến độ/công suất, nhật ký quyết định và yêu cầu thay đổi |
| Trước SIT/UAT | Kiểm tra đủ dữ liệu, môi trường, vai trò, người kiểm thử và kịch bản liên phòng ban | Biên bản sẵn sàng kiểm thử, danh sách lỗi theo mức độ |
| Trước go-live | Đánh giá toàn diện tiêu chí go/no-go, phương án cutover và quay lui | Biên bản quyết định có thẩm quyền và bằng chứng nghiệm thu |
| Sau go-live | Đo ổn định vận hành, tỷ lệ sử dụng quy trình mới, sự cố và chi phí hỗ trợ | Báo cáo hypercare, danh sách tồn đọng, biên bản bàn giao vận hành |

Các dấu hiệu nên **kích hoạt quyết định sớm**, thay vì chờ tới lúc vượt ngân sách hoặc trễ mốc: dự báo EAC vượt hạn mức; một hạng mục trên đường găng mất phần đệm; SME không đáp ứng lịch UAT; tỷ lệ lỗi nghiêm trọng không giảm; dữ liệu đối soát chưa đạt; người dùng liên tục phải dùng bảng tính ngoài ERP; yêu cầu thay đổi chưa được duyệt nhưng đã bắt đầu thực hiện. Ngưỡng cảnh báo cụ thể phải được dự án phê duyệt theo mức rủi ro và quy mô của mình, không lấy một tỷ lệ chung áp đặt cho mọi tổ chức.

Khi có vấn đề, báo cáo điều hành nên trình bày ngắn gọn **vấn đề → nguyên nhân → tác động định lượng → các lựa chọn → khuyến nghị → người quyết định → hạn chót**, tránh chỉ báo màu đỏ mà không cho biết phải làm gì.

## 9. Bài tập tự áp dụng

**Đề bài.** Một doanh nghiệp còn 10 tuần tới mốc go-live bắt buộc. Đợt đầu gồm mua hàng, kho, kế toán; một tích hợp báo cáo phụ trợ mất 4 tuần và không nằm trên chuỗi xử lý giao dịch bắt buộc. Ngân sách còn có thể sử dụng là 250 triệu đồng; thay đổi báo cáo dự kiến hết 180 triệu đồng. Nhóm UAT cần 24 người-tuần trong 6 tuần tới, nhưng hiện chỉ huy động được 3 SME ở mức 50% thời gian. Chủ bộ phận cho biết nhân viên đang phải học đồng thời một quy trình phê duyệt mua hàng mới.

Hãy tự trả lời:

1. Năng lực SME hiện có trong sáu tuần là bao nhiêu người-tuần, thiếu bao nhiêu so với nhu cầu UAT?
2. Dù khoản 180 triệu nằm trong 250 triệu còn có thể sử dụng, có đủ cơ sở đưa báo cáo phụ trợ vào đợt đầu không? Cần thêm thông tin gì để quyết định?
3. Nếu không thể thay đổi ngày go-live, hãy đề xuất một cách điều chỉnh phạm vi và hai hoạt động giúp người dùng tiếp nhận thay đổi.
4. Kể tên ít nhất ba bằng chứng cần có trước khi ra quyết định go/no-go.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Công suất hiện có là `3 × 0,5 × 6 = 9 người-tuần`; thiếu `24 − 9 = 15 người-tuần`. Cần kiểm tra năng lực theo vai trò và tuần, không chỉ tổng số.
2. Chưa đủ cơ sở. Phải xem báo cáo có bắt buộc không, còn phụ thuộc kỹ thuật nào, ảnh hưởng UAT và dữ liệu ra sao, nguồn lực từ đâu, chi phí phát sinh thêm và mức dự phòng thực sự được phép sử dụng. Việc “đủ tiền” không đồng nghĩa “đủ thời gian, người và mức sẵn sàng”.
3. Có thể chuyển báo cáo phụ trợ sang đợt sau, ưu tiên nghiệm thu ba luồng bắt buộc; đào tạo thực hành theo vai trò và bố trí key user/hỗ trợ sát thời điểm chuyển đổi, đồng thời giải phóng SME cho UAT.
4. Ví dụ: biên bản UAT của chủ nghiệp vụ; kết quả đối soát dữ liệu; danh sách và phương án xử lý lỗi nghiêm trọng; bằng chứng kiểm tra phân quyền; kế hoạch cutover/quay lui; lịch trực hỗ trợ sau go-live.

</details>

## 10. Các sai lầm thường gặp và điểm cần ghi nhớ

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ dự toán phí phần mềm và tư vấn | Thiếu chi phí dữ liệu, tích hợp, đào tạo, vận hành | Lập TCO, phân rã chi phí và quản lý dự phòng |
| Dùng ngày go-live làm thước đo thành công duy nhất | Chuyển đổi khi số dư, quyền hoặc quy trình chưa sẵn sàng | Đặt tiêu chí go/no-go và nghiệm thu theo bằng chứng |
| Phân công SME “kiêm nhiệm” mà không cấp thời gian | Quyết định nghiệp vụ, UAT và chuẩn hóa dữ liệu bị trễ | Cam kết FTE theo tuần; có người thay thế và người phê duyệt |
| Chấp thuận thay đổi nhỏ mà không đánh giá liên phòng ban | Phát sinh kiểm thử, chỉnh dữ liệu và chậm tích hợp | Kiểm soát thay đổi theo tác động toàn quy trình |
| Chỉ đào tạo một buổi trước go-live | Người dùng quay lại thao tác ngoài hệ thống | Đào tạo theo vai trò, thực hành, đo mức sử dụng và hypercare |

Việc quản trị bốn ràng buộc là một quá trình ra quyết định liên tục. **Ngân sách** xác định năng lực tài chính; **thời gian** tạo các mốc phụ thuộc; **nguồn lực** quyết định công suất thực thi; **khả năng thay đổi** quyết định hệ thống mới có được sử dụng đúng và bền vững hay không. Một phương án triển khai ERP tốt phải chứng minh rằng phạm vi đã chọn có đủ điều kiện **tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi và hỗ trợ vận hành** trong những giới hạn thực tế của doanh nghiệp.
