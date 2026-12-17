# Chọn cách làm theo pha, lặp hoặc kết hợp phù hợp từng nhóm deliverable

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **triển khai theo pha** (*phased rollout*), **phát triển và bàn giao theo vòng lặp** (*iterative delivery*) và cách làm **kết hợp** (*hybrid*) trong dự án ERP.
2. Chọn cách tổ chức phù hợp cho từng nhóm deliverable dựa trên mức độ phụ thuộc, rủi ro, độ bất định, khả năng kiểm thử, mức sẵn sàng dữ liệu và tác động thay đổi đến người dùng.
3. Xác định ranh giới pha, vòng lặp và đợt go-live sao cho không làm đứt quy trình đầu–cuối hoặc tạo hai nguồn dữ liệu không được kiểm soát.
4. Lập kế hoạch deliverable có chủ sở hữu, đầu ra, tiêu chí chấp nhận, phụ thuộc, môi trường, dữ liệu, kiểm thử, điều kiện chuyển tiếp và phương án xử lý khi không đạt.
5. Kết hợp workshop fit-gap, cấu hình, tích hợp, chuyển đổi dữ liệu, SIT/UAT, đào tạo, cutover và hypercare thành lộ trình có thể điều phối.
6. Theo dõi tiến độ và chất lượng theo kết quả bàn giao, phát hiện sớm khi cách làm hiện tại không còn phù hợp và điều chỉnh có phê duyệt.

Bài thuộc chương **Lộ trình và kế hoạch** của **ERP_IMPLEMENTATION**. Module này tập trung lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Vì sao không nên áp dụng một cách làm duy nhất cho mọi deliverable?

Một dự án ERP có nhiều loại đầu ra rất khác nhau. Có đầu ra cần quyết định kiến trúc và kiểm soát trước khi các nhóm khác có thể làm; có phần chức năng nên được thử sớm bằng dữ liệu thật đã ẩn danh; có công việc phải lặp nhiều lần để làm sạch và đối soát dữ liệu; và có hoạt động chuyển đổi production cần trình tự, thời điểm, người quyết định cùng điều kiện go/no-go rõ ràng.

Nếu ép tất cả vào một kế hoạch tuần tự dài, người dùng có thể chỉ nhìn thấy hệ thống gần cuối dự án, lúc đó phát hiện sai thiết kế sẽ tốn kém. Nếu cho mọi việc chạy lặp tự do, nhóm có thể thay đổi cấu hình khi dữ liệu, tích hợp và kiểm soát chưa ổn định; kết quả là nhiều phiên bản không thể nghiệm thu hoặc không biết phiên bản nào được phép chuyển production.

Cần phân biệt ba quyết định:

- **Triển khai theo pha:** chia phạm vi đưa vào sử dụng thành các phần có ranh giới, ví dụ theo pháp nhân, chi nhánh, phân hệ hoặc nhóm quy trình. Mỗi pha có điều kiện sẵn sàng, go-live và ổn định riêng.
- **Làm việc theo vòng lặp:** chia việc thiết kế, cấu hình, phát triển, kiểm thử và phản hồi thành các chu kỳ ngắn; mỗi chu kỳ tạo ra phần kết quả có thể xem xét và kiểm tra.
- **Cách làm kết hợp:** chọn phương pháp khác nhau cho từng nhóm deliverable, nhưng thống nhất kiến trúc, dữ liệu, kiểm soát, quản trị thay đổi và các cổng nghiệm thu.

**Triển khai theo pha và làm việc theo vòng lặp không loại trừ nhau.** Một dự án có thể rollout theo ba đợt chi nhánh, trong mỗi đợt dùng các vòng lặp hai tuần để cấu hình, trình diễn, sửa và kiểm thử. Đợt go-live vẫn phải qua cổng kiểm soát chính thức.

~~~mermaid
flowchart TB
    A["Mục tiêu, phạm vi và ràng buộc ERP"] --> B["Chia nhóm deliverable và phụ thuộc"]
    B --> C["Chọn cách làm cho từng nhóm"]
    C --> D["Vòng lặp: thiết kế / cấu hình / demo / phản hồi"]
    D --> E["Tích hợp và kiểm thử liên phòng ban"]
    E --> F["Cổng sẵn sàng của pha"]
    F --> G["Cutover và go-live có kiểm soát"]
    G --> H["Hypercare, ổn định và đánh giá"]
    H --> I{"Còn đợt rollout tiếp theo?"}
    I -- "Có" --> B
    I -- "Không" --> J["Bàn giao vận hành và đóng dự án"]
~~~

## 2. Ba cách tổ chức công việc

### 2.1. Triển khai theo pha

Một pha là một phạm vi nghiệp vụ hoặc đơn vị tổ chức được chuẩn bị, kiểm thử và đưa vào vận hành theo một kế hoạch có điều kiện đầu vào/đầu ra. Ranh giới pha có thể theo:

- **Địa điểm/đơn vị:** trụ sở, chi nhánh, nhà máy, kho hoặc pháp nhân.
- **Phân hệ/quy trình:** tài chính, mua hàng, kho, bán hàng, sản xuất hoặc chuỗi nghiệp vụ đã xác định.
- **Nhóm người dùng:** một đơn vị nghiệp vụ hoặc nhóm có mô hình vận hành tương đồng.
- **Năng lực:** chức năng nền trước, năng lực nâng cao sau, nếu ranh giới dữ liệu và vận hành được kiểm soát.

**Ưu điểm:** giới hạn phạm vi rủi ro mỗi đợt, học từ nơi triển khai trước, phân bổ nguồn lực và đào tạo theo từng nhóm. Có thể giữ các đơn vị chưa chuyển đổi trên hệ thống cũ trong thời gian chuyển tiếp có kiểm soát.

**Rủi ro:** kéo dài thời gian tồn tại hai cách làm, tăng tích hợp tạm, đồng bộ dữ liệu giữa hệ thống cũ–mới, vận hành song song và chi phí hỗ trợ. Nếu chia theo phân hệ nhưng giao dịch đầu–cuối đi qua nhiều phân hệ, có thể tạo ra quy trình bị đứt đoạn.

Một pha không nên được định nghĩa chỉ bằng “hoàn tất cài module”. Cần xác định **phạm vi giao dịch, người dùng, dữ liệu, quy trình, tích hợp, báo cáo, kiểm soát, hỗ trợ và trách nhiệm vận hành**.

### 2.2. Làm việc theo vòng lặp

Vòng lặp là chu kỳ có thời hạn để nhóm làm rõ yêu cầu, cấu hình hoặc phát triển một phần giải pháp, trình diễn, kiểm thử và nhận phản hồi. Mỗi vòng cần có:

1. Mục tiêu và phạm vi nhỏ có thể hoàn thành.
2. Người quyết định và người dùng tham gia.
3. Đầu vào đã sẵn sàng, dữ liệu và môi trường thích hợp.
4. Đầu ra có thể trình diễn/kiểm tra.
5. Tiêu chí chấp nhận và bằng chứng.
6. Danh sách vấn đề, quyết định và công việc tiếp theo.

**Ưu điểm:** phát hiện sớm khoảng chênh lệch, giảm giả định kéo dài, giúp người dùng hiểu quy trình đích qua tình huống cụ thể và điều chỉnh backlog theo phản hồi.

**Rủi ro:** thay đổi liên tục, thiếu tài liệu, nợ kỹ thuật, bỏ qua phụ thuộc liên phòng ban, demo không đại diện cho production hoặc nhóm hiểu nhầm “đã hoàn thành một vòng” là “đã nghiệm thu”.

Một vòng lặp chỉ tạo **increment có thể kiểm chứng** khi có tiêu chí chất lượng và tích hợp phù hợp. Một màn hình chạy được với dữ liệu giả nhưng chưa có quyền, xử lý lỗi, log, báo cáo hoặc đối soát chưa chắc là deliverable đủ điều kiện đưa vào pha.

### 2.3. Cách làm kết hợp

Cách làm kết hợp áp dụng nhịp triển khai phù hợp theo tính chất công việc. Ví dụ:

- Chốt kiến trúc, mô hình tổ chức, nguyên tắc dữ liệu và kiểm soát qua các mốc phê duyệt.
- Thực hiện fit-gap, thiết kế quy trình và cấu hình theo vòng lặp có workshop với key user.
- Phát triển tích hợp theo lát cắt nghiệp vụ, kiểm tra liên tục bằng môi trường SIT.
- Chuyển đổi dữ liệu qua nhiều lần diễn tập, đối soát và sửa mapping.
- Đào tạo theo vai trò và theo đợt rollout.
- Cutover production theo checklist, trình tự và cổng go/no-go được kiểm soát.

Cách làm kết hợp **không có nghĩa mỗi nhóm tự dùng phương pháp riêng mà không phối hợp**. Các nhóm phải chia sẻ baseline, định nghĩa dữ liệu, lịch môi trường, giao diện tích hợp, quyết định kiến trúc, tiêu chí chất lượng và kế hoạch release.

## 3. Phân biệt ba cấp độ: vòng lặp, release và pha rollout

Các từ “sprint”, “release” và “wave” thường bị dùng lẫn nhau. Trong kế hoạch ERP, nên định nghĩa rõ:

| Cấp độ | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Vòng lặp (iteration)** | Nhóm sẽ hoàn thành và nhận phản hồi phần nào trong chu kỳ ngắn? | Hai tuần hoàn thiện workflow duyệt mua và kiểm tra quyền. |
| **Release/increment** | Tập cấu hình, mã, tài liệu và kiểm thử nào được đóng gói thành một baseline có thể triển khai vào môi trường mục tiêu? | Phiên bản tích hợp đơn mua–nhận kho đã qua kiểm thử trong môi trường SIT. |
| **Pha/đợt rollout (wave)** | Nhóm người dùng, đơn vị hoặc quy trình nào được chuyển sang vận hành chính thức? | Hai chi nhánh chuyển sang ERP sau khi pilot đạt điều kiện. |

Một vòng lặp có thể chưa tạo release; một release có thể chứa kết quả của nhiều vòng; một pha rollout có thể dùng nhiều release. Không nên mặc định mỗi sprint đều phải đưa lên production.

### 3.1. Các cổng quản trị vẫn cần giữ

Dù dùng vòng lặp ngắn, một số quyết định vẫn phải được quản trị ở cấp dự án:

- **Design baseline:** quy trình, kiến trúc, mô hình dữ liệu và kiểm soát được phê duyệt cho phạm vi.
- **Build/configuration baseline:** phiên bản cấu hình, extension, tích hợp và tài liệu có thể truy vết.
- **SIT exit:** các luồng tích hợp quan trọng và lỗi theo mức độ đã đạt tiêu chí.
- **UAT exit:** chủ quy trình và người dùng xác nhận nghiệp vụ, quyền và ngoại lệ.
- **Migration readiness:** dữ liệu đã làm sạch, chuyển thử, đối soát và có chủ thể chấp nhận.
- **Cutover readiness:** nhân sự, dữ liệu, hạ tầng, quyền, tích hợp, hỗ trợ và phương án quay lui sẵn sàng.
- **Go/no-go:** người có thẩm quyền quyết định dựa trên bằng chứng và rủi ro còn lại.
- **Handover/closure:** đội vận hành nhận tài liệu, quyền, runbook, lỗi tồn và trách nhiệm hỗ trợ.

Vòng lặp có thể chạy liên tục **bên trong** các cổng này. Cổng không phải thủ tục ký giấy hình thức; nó xác nhận hệ thống và tổ chức đã đủ điều kiện chuyển sang mức rủi ro tiếp theo.

## 4. Chọn cách làm theo đặc tính của từng nhóm deliverable

Không phân loại chỉ theo tên phòng ban hoặc tên module. Hãy xem đầu ra, độ bất định, mức liên kết, mức rủi ro và cách kiểm chứng.

| Nhóm deliverable | Cách làm thường phù hợp | Vì sao | Điều kiện/cổng cần giữ |
|---|---|---|---|
| **Mục tiêu, phạm vi, kiến trúc tổng thể** | Theo pha/mốc phê duyệt; có vòng lặp làm rõ trước khi baseline | Quyết định nền ảnh hưởng nhiều nhóm, thay đổi muộn có tác động lớn | Phạm vi, giả định, kiến trúc và nguyên tắc tích hợp được phê duyệt |
| **Fit-gap và thiết kế quy trình** | Vòng lặp workshop theo quy trình, sau đó chốt baseline theo miền nghiệp vụ | Cần phản hồi người dùng và thử ngoại lệ; hiểu biết tăng dần | Chủ quy trình ký quyết định, gap có owner và thời hạn |
| **Cấu hình ERP chuẩn** | Vòng lặp ngắn theo quy trình/role, tích hợp liên tục vào baseline | Dễ trình diễn và điều chỉnh theo phản hồi | Quản lý cấu hình, quyền, kiểm thử hồi quy và release |
| **Extension/tùy biến** | Vòng lặp kỹ thuật nhỏ; review kiến trúc và kiểm thử chặt | Độ bất định kỹ thuật cao, cần kiểm tra sớm tính tương thích | Quyền mã, bảo mật, dependency, tài liệu, nâng cấp và phê duyệt gap |
| **Tích hợp hệ thống** | Vòng lặp theo lát cắt đầu–cuối, kết hợp cổng hợp đồng dữ liệu | Lỗi nằm ở ranh giới hệ thống, cần thử sớm payload, retry và đối soát | API/contract được duyệt, môi trường SIT, xử lý lỗi và owner hai phía |
| **Di chuyển dữ liệu** | Lặp qua nhiều đợt chuyển thử; cutover cuối theo trình tự chặt | Chất lượng dữ liệu chỉ rõ khi mapping và đối soát trên mẫu thực | Chủ dữ liệu, số dư, dữ liệu mở, log lỗi, kiểm soát trùng và ký chấp nhận |
| **Phân quyền và SoD** | Thiết kế theo baseline kiểm soát; thử lặp theo role và tình huống | Quyền có liên hệ nhiều quy trình, sai quyền có thể gây hậu quả cao | Chủ quy trình, IT/bảo mật duyệt; kiểm thử cả được phép và bị cấm |
| **Báo cáo và dashboard** | Prototype lặp; chốt định nghĩa chỉ tiêu và đối soát nguồn theo mốc | Người dùng cần phản hồi cách đọc; số liệu phải có định nghĩa thống nhất | Chủ dữ liệu, công thức, kỳ, nguồn và đối soát được duyệt |
| **Đào tạo và quản lý thay đổi** | Thiết kế theo vai trò, triển khai theo từng wave; cập nhật sau mỗi vòng | Nội dung phụ thuộc quy trình và thời điểm người dùng chuyển đổi | Tài liệu theo phiên bản, người hướng dẫn, xác nhận mức sẵn sàng |
| **SIT/UAT và regression** | Thực hiện liên tục theo vòng lặp, chốt exit theo release/pha | Phát hiện sớm lỗi nhưng cần kiểm chứng đầy đủ luồng | Coverage, lỗi nghiêm trọng, bằng chứng và người ký |
| **Cutover và go-live** | Theo kế hoạch pha/mốc cố định, checklist và diễn tập | Nhiều thao tác phụ thuộc thời điểm, khó đảo ngược và cần đồng bộ | Go/no-go, phương án quay lui/khôi phục, owner và lịch trực |
| **Hypercare và bàn giao vận hành** | Theo pha sau từng go-live, có chu kỳ rà soát và đóng lỗi | Tải hỗ trợ biến động sau chuyển đổi; cần ổn định trước wave kế tiếp | Tiêu chí ổn định, SLA, runbook, quyền và chuyển giao rõ |

Đây là **hướng lựa chọn tham khảo**, không phải quy tắc cứng. Một nhóm deliverable có thể dùng hai cách ở các cấp khác nhau: ví dụ dữ liệu được làm sạch theo vòng lặp, nhưng đợt chuyển dữ liệu production vẫn phải đi qua một cutover gate.

## 5. Bộ tiêu chí quyết định cách làm

Trước khi chọn phased, iterative hay hybrid cho một deliverable, đánh giá các yếu tố sau:

### 5.1. Độ bất định và khả năng nhận phản hồi

- Yêu cầu đã rõ, quy tắc ổn định và dễ kiểm chứng chưa?
- Người dùng có thể xem kết quả sớm và đưa phản hồi có giá trị không?
- Có thể chia thành phần nhỏ mà vẫn có kết quả nghiệp vụ có nghĩa không?
- Cần thử một nguyên mẫu để làm rõ quy trình hoặc công nghệ không?

Độ bất định cao thường phù hợp với **vòng lặp ngắn**, nhưng cần giới hạn phạm vi và baseline. Độ bất định thấp, phụ thuộc chặt và yêu cầu phê duyệt nhiều có thể cần **mốc tuần tự** rõ hơn.

### 5.2. Mức phụ thuộc và tính liên kết đầu–cuối

- Deliverable có phụ thuộc master data, mô hình tổ chức, quyền, API hoặc quyết định kiến trúc không?
- Có thể kiểm thử độc lập hay phải có nhiều phòng ban/hệ thống?
- Nếu chia nhỏ, có tạo hai nguồn dữ liệu hoặc một quy trình bị đứt giữa hệ thống cũ và mới không?
- Có cần một đợt rollout chung cho các nhóm cùng xử lý một giao dịch không?

Phụ thuộc cao đòi hỏi **lập bản đồ phụ thuộc và thứ tự tích hợp** trước khi chia việc. Có thể phát triển từng phần nhưng phải có môi trường và hợp đồng giao diện để kiểm chứng.

### 5.3. Mức rủi ro và khả năng đảo ngược

- Sai sót có gây thanh toán, ghi sổ, xuất hàng hoặc vi phạm quyền không?
- Có thể rollback một cấu hình hoặc giao dịch không?
- Có cách chạy thử trên dữ liệu giả lập/ẩn danh và môi trường cô lập không?
- Có yêu cầu kiểm toán, phê duyệt hoặc bằng chứng bắt buộc trước khi thay đổi?

Rủi ro cao hoặc khó đảo ngược cần **cổng phê duyệt, thử nghiệm và cutover chặt**, dù công việc phân tích/phát triển bên trong vẫn có thể làm theo vòng lặp.

### 5.4. Khả năng phân tách và tái sử dụng

- Có thể nhóm theo quy trình, chi nhánh, loại giao dịch hay năng lực mà không ảnh hưởng phần còn lại?
- Đơn vị sau có dùng lại template, dữ liệu chủ và role của đơn vị trước không?
- Khác biệt địa phương có được quản lý như cấu hình hay tạo một nhánh tùy biến riêng?
- Có thể đo được chất lượng của từng deliverable độc lập không?

Khả năng tái sử dụng cao hỗ trợ rollout theo wave; khác biệt lớn giữa các đơn vị có thể làm giảm lợi ích của việc nhân rộng mẫu.

## 6. Ma trận chấm điểm lựa chọn cách làm

Có thể dùng thang **1–5** để buộc nhóm dự án thảo luận có cấu trúc. Đây là công cụ tham khảo, không thay quyết định quản trị.

| Tiêu chí | Điểm 1 | Điểm 3 | Điểm 5 | Xu hướng |
|---|---|---|---|---|
| Độ bất định/yêu cầu chưa rõ | Đã ổn định | Còn một số giả định | Chưa rõ, cần học qua thử nghiệm | Điểm cao nghiêng về lặp |
| Khả năng demo/phản hồi sớm | Khó có kết quả từng phần | Có thể thử một số lát cắt | Dễ trình diễn, người dùng phản hồi nhanh | Điểm cao nghiêng về lặp |
| Phụ thuộc giữa nhóm | Ít, độc lập | Có phụ thuộc có thể quản lý | Rất nhiều phụ thuộc và phải chốt thứ tự | Điểm cao nghiêng về pha/gate |
| Rủi ro và khó đảo ngược | Thấp, dễ hoàn tác | Trung bình | Cao, ảnh hưởng production/kiểm soát | Điểm cao nghiêng về gate chặt |
| Khả năng chia nhỏ | Chia nhỏ được, vẫn có giá trị | Chia theo một số lát cắt | Khó tách mà không đứt quy trình | Điểm cao nghiêng về pha tích hợp |
| Tính tương đồng giữa đơn vị rollout | Rất tương đồng | Khác biệt có thể cấu hình | Khác biệt lớn, nhiều ngoại lệ | Điểm cao làm giảm khả năng nhân wave |
| Sự sẵn sàng của người dùng | Có người tham gia thường xuyên | Có lịch theo mốc | Chỉ có thể tham gia ở các mốc cố định | Điểm cao có thể cần workshop/gate theo lịch |

Không cộng tất cả điểm thành một con số duy nhất rồi chọn phương pháp. Hãy đọc **hồ sơ tiêu chí**: một deliverable có bất định cao nhưng rủi ro production cũng cao có thể cần **lặp trong môi trường test, cổng kiểm soát trước release**. Đó là lựa chọn kết hợp.

### 6.1. Câu hỏi quyết định nhanh

1. Có thể tạo kết quả nhỏ, có ý nghĩa và kiểm chứng trong một chu kỳ không? Nếu có, cân nhắc vòng lặp.
2. Có phụ thuộc hoặc rủi ro cần phê duyệt trước khi chuyển bước không? Nếu có, đặt gate.
3. Có thể đưa từng đơn vị/quy trình vào sử dụng độc lập mà không đứt dữ liệu và trách nhiệm không? Nếu có, cân nhắc phased rollout.
4. Cần vừa học nhanh vừa giữ kiểm soát ở mốc triển khai production? Chọn hybrid.
5. Nếu chia pha tạo vận hành hai hệ thống, ai chịu trách nhiệm đồng bộ và đối soát trong thời gian chuyển tiếp? Nếu chưa có câu trả lời, chưa nên chốt ranh giới pha.

## 7. Chia deliverable thành gói công việc có thể quản lý

Mỗi deliverable hoặc work package nên có một **định nghĩa hoàn thành** và thông tin phụ thuộc rõ ràng:

| Trường | Nội dung |
|---|---|
| Mã và tên deliverable | ID duy nhất, tên đầu ra, quy trình/đơn vị liên quan. |
| Kết quả nghiệp vụ | Vấn đề hoặc năng lực mà đầu ra giải quyết. |
| Phạm vi và ngoài phạm vi | Bao gồm phân hệ, vai trò, chi nhánh, loại giao dịch nào; phần nào để sau. |
| Chủ sở hữu | Người chịu trách nhiệm đầu ra, người quyết định nghiệp vụ, nhóm thực hiện. |
| Cách làm | Phased, iterative hoặc hybrid; nhịp vòng lặp và mốc phê duyệt. |
| Đầu vào/phụ thuộc | Yêu cầu, dữ liệu, cấu hình, API, môi trường, người dùng và quyết định cần có. |
| Tiêu chí chấp nhận | Hành vi, dữ liệu, quyền, lỗi/ngoại lệ, tài liệu và bằng chứng. |
| Kế hoạch kiểm thử | Unit/config test, SIT, UAT, regression, dữ liệu và điều kiện tải/an toàn nếu liên quan. |
| Baseline và phiên bản | Mốc cấu hình/mã/tài liệu được thử và release được chấp nhận. |
| Rủi ro và phương án | Rủi ro còn lại, cách xử lý, rollback/khôi phục và người quyết định. |
| Điều kiện chuyển tiếp | Điều kiện để bàn giao cho nhóm khác, vào pha tiếp theo hoặc production. |

Không nên tạo deliverable quá lớn như “hoàn tất module kho” nếu bên trong có nhiều đầu ra độc lập; cũng không chia quá nhỏ thành các tác vụ không tạo ra kết quả kiểm chứng được. Chọn độ hạt sao cho **có chủ, có kết quả, có phụ thuộc và có thể nghiệm thu**.

## 8. Thiết kế lộ trình kết hợp từ nền tảng đến rollout

Một lộ trình ERP thường có các lớp phụ thuộc:

1. **Nền tảng quản trị:** phạm vi, kiến trúc, môi trường, tổ chức, nguyên tắc dữ liệu, quyền và tích hợp.
2. **Thiết kế quy trình:** khảo sát AS-IS, fit-gap, quy trình TO-BE, vai trò, kiểm soát và tiêu chí chấp nhận.
3. **Xây dựng năng lực:** cấu hình, extension được duyệt, tích hợp, báo cáo và dữ liệu.
4. **Kiểm thử:** kiểm tra từng phần, SIT, UAT, regression, kiểm thử quyền và ngoại lệ.
5. **Sẵn sàng chuyển đổi:** làm sạch/chuyển dữ liệu, đào tạo, diễn tập cutover, hỗ trợ và quyết định go/no-go.
6. **Vận hành và nhân rộng:** go-live, hypercare, đánh giá, sửa lỗi và chuẩn bị wave tiếp.

Trong mỗi lớp có thể dùng vòng lặp để làm rõ và hoàn thiện. Các lớp không nhất thiết phải hoàn thành toàn bộ trên toàn doanh nghiệp trước khi có một pilot, nhưng **điều kiện nền tảng đủ dùng cho pilot** phải được xác nhận.

### 8.1. Ví dụ cấu trúc roadmap

~~~mermaid
flowchart TB
    A["Pha 0: Nền tảng và quản trị"] --> B["Pha 1: Pilot đầu-cuối"]
    B --> C["Đánh giá kết quả và chuẩn hóa template"]
    C --> D["Pha 2: Rollout các đơn vị tương đồng"]
    D --> E["Pha 3: Mở rộng năng lực và đơn vị còn lại"]
    subgraph I["Vòng lặp xuyên suốt trong mỗi pha"]
      I1["Workshop / fit-gap"] --> I2["Cấu hình / tích hợp"]
      I2 --> I3["Demo / SIT / phản hồi"]
      I3 --> I4["Sửa / regression / cập nhật tài liệu"]
      I4 --> I1
    end
~~~

Cần định nghĩa rõ phần nào là **đầu ra của pha**, phần nào là **hoạt động lặp bên trong pha**. Đừng để một vòng lặp liên tục thay đổi cấu hình sau khi đã chốt release candidate mà không có kiểm soát baseline.

## 9. Ví dụ xuyên suốt: doanh nghiệp có sáu chi nhánh

**Tình huống hoàn toàn giả định:** Công ty phân phối Minh Phát có trụ sở chính và **5 chi nhánh**, đang dùng hệ thống cũ cho mua hàng, kho, bán hàng và kế toán. Mục tiêu là triển khai ERP trong **12 tháng** cho:

- Tài chính và kế toán tổng hợp.
- Mua hàng, nhận hàng và quản lý tồn kho.
- Bán hàng, giao hàng và công nợ khách hàng.
- Tích hợp WMS tại kho trung tâm.
- Danh mục khách hàng, nhà cung cấp, hàng hóa và dữ liệu số dư/đơn mở.
- Phân quyền theo công ty, chi nhánh và kho.

Hai chi nhánh có quy trình tương đối giống nhau; ba chi nhánh còn lại có khác biệt về kho và cách giao hàng. Nguồn lực key user có hạn, cần thử trước luồng đầu–cuối và không thể chuyển toàn bộ cùng một ngày.

### 9.1. Phân nhóm deliverable và cách làm

| Nhóm | Cách tổ chức | Lý do và cổng kiểm soát |
|---|---|---|
| Kiến trúc, mô hình công ty/kho, nguyên tắc mã | Mốc thiết kế/phê duyệt; thử mẫu sớm | Quyết định nền ảnh hưởng tất cả chi nhánh; phải chốt định danh và quyền trước migration. |
| Quy trình mua–nhận–hóa đơn | Workshop theo vòng lặp | Cần chủ mua hàng, kho, kế toán thử cả nhận đủ/thiếu và chênh lệch. |
| Workflow duyệt và SoD | Thiết kế baseline + vòng lặp thử theo vai trò | Sai quyền có rủi ro cao; phải có chủ nghiệp vụ/bảo mật phê duyệt. |
| Connector ERP–WMS | Vòng lặp kỹ thuật theo lát cắt giao dịch | Cần sớm kiểm tra thông điệp, retry, trùng, lỗi và đối soát. |
| Dữ liệu chủ và số dư | Làm sạch, chuyển thử và đối soát lặp nhiều vòng | Lỗi mapping chỉ rõ khi chạy trên dữ liệu đại diện; chủ dữ liệu phải xác nhận. |
| Báo cáo tài chính và kho | Prototype theo vòng lặp, khóa công thức trước UAT | Người dùng phản hồi cách đọc nhưng số liệu phải đối soát được với nguồn. |
| Đào tạo | Chuẩn hóa theo role, triển khai theo từng wave | Nội dung cần khớp cấu hình và thời điểm người dùng chuyển sang ERP. |
| Cutover/hypercare | Theo kế hoạch từng wave, gate chính thức | Phải có dữ liệu, nhân sự, hỗ trợ, quyền, tích hợp và quyết định go/no-go. |

### 9.2. Lộ trình 12 tháng minh họa

Các tháng và phạm vi dưới đây là giả định để học cách lập kế hoạch; lịch thực tế phải dựa vào nguồn lực, hợp đồng, độ sẵn sàng dữ liệu và kết quả fit-gap.

| Thời gian | Pha và đầu ra chính | Cách làm bên trong | Cổng quyết định |
|---|---|---|---|
| **Tháng 1–2** | Pha 0: kiến trúc, phạm vi, mô hình tổ chức/kho, dữ liệu chủ, quyền, môi trường và kế hoạch tích hợp | Workshop theo quy trình; prototype cho mô hình kho và báo cáo; review kiến trúc theo mốc | Baseline thiết kế và điều kiện bắt đầu build |
| **Tháng 3–5** | Pha 1: pilot tại trụ sở và một chi nhánh; mua–nhận–kho–bán–kế toán, WMS, migration | Vòng lặp cấu hình hai tuần; demo; SIT liên phòng ban; diễn tập chuyển dữ liệu | UAT, đối soát, cutover rehearsal và go/no-go pilot |
| **Tháng 6–7** | Pha 1 ổn định và chuẩn hóa template | Hypercare, rà lỗi, cải tiến theo backlog, cập nhật hướng dẫn và mẫu dữ liệu | Tiêu chí ổn định và phê duyệt template nhân rộng |
| **Tháng 8–9** | Pha 2: rollout hai chi nhánh có quy trình tương đồng | Tái sử dụng template; vòng lặp xử lý khác biệt địa phương; test regression và UAT theo đơn vị | Mỗi chi nhánh qua gate dữ liệu, đào tạo, kiểm thử và go-live |
| **Tháng 10–11** | Pha 3: rollout ba chi nhánh còn lại, xử lý khác biệt kho/giao hàng | Vòng lặp fit-gap cho biến thể; tích hợp và đối soát theo từng đơn vị; rehearsal riêng | Không go-live nếu ngoại lệ trọng yếu chưa có quyết định |
| **Tháng 12** | Ổn định toàn phạm vi, bàn giao vận hành và tổng kết | Rà soát KPI, tồn lỗi, runbook, phân quyền, SLA và kế hoạch cải tiến | Chủ vận hành nhận trách nhiệm; đóng các điều kiện nghiệm thu |

Trong ví dụ này, **pilot là một pha rollout**, còn các vòng lặp hai tuần là cách hoàn thiện deliverable trong pha. Hai chi nhánh tương đồng có thể được nhóm trong cùng một wave nếu nguồn lực và điều kiện sẵn sàng cho phép; ba chi nhánh khác biệt có thể cần kiểm tra riêng hoặc chia nhỏ.

### 9.3. Ranh giới quy trình không được chia tùy tiện

Nếu một đơn bán cần kiểm tra tín dụng ở trụ sở, xác nhận tồn tại chi nhánh, xuất hàng tại kho và lập hóa đơn ở kế toán, không thể đưa riêng “bán hàng” lên ERP nhưng để “kho” và “kế toán” ở hệ thống cũ mà không thiết kế cách giao dịch đi qua hai môi trường.

Trước khi chia theo module hoặc chi nhánh, phải quyết định:

- Hệ thống nào là **nguồn chính thức** cho từng loại dữ liệu và trạng thái trong giai đoạn chuyển tiếp?
- Định danh giao dịch, cơ chế đồng bộ và xử lý trùng/lỗi là gì?
- Đơn mở, phiếu nhận chưa hóa đơn, hàng đang giao và công nợ được quản lý ở đâu?
- Ai chịu trách nhiệm đối soát hai phía, tần suất nào và điều kiện đóng sai lệch?
- Người dùng cần quyền nào để xử lý xuyên hệ thống?
- Khi có lỗi hoặc hệ thống ngừng, giao dịch tạm dừng hay có quy trình dự phòng nào được duyệt?

Nếu chưa có câu trả lời, ranh giới rollout chưa đủ an toàn để đưa vào kế hoạch.

## 10. Quản lý phụ thuộc giữa các nhóm deliverable

Sơ đồ phụ thuộc phải thể hiện **đầu ra nào là điều kiện để nhóm khác bắt đầu hoặc được nghiệm thu**.

| Deliverable đầu vào | Deliverable phụ thuộc | Vì sao |
|---|---|---|
| Mô hình công ty/chi nhánh/kho | Mapping dữ liệu, phân quyền, báo cáo và migration | Thiếu cấu trúc tổ chức sẽ làm sai phạm vi dữ liệu và số dư. |
| Mã hàng/UOM và quy tắc dữ liệu chủ | Tích hợp, mua hàng, kho, bán hàng và báo cáo | Các hệ thống phải dùng định danh và đơn vị tương thích. |
| Fit-gap và TO-BE đã duyệt | Cấu hình, extension, test case và đào tạo | Tránh xây chức năng theo yêu cầu chưa quyết định. |
| Ma trận vai trò/SoD | Workflow, test quyền, UAT và go-live | Quyền phải được kiểm chứng trước khi chuyển production. |
| Hợp đồng API và mô hình lỗi | Phát triển connector, SIT và vận hành tích hợp | Cần định nghĩa trạng thái thành công/thất bại và retry. |
| Migration mapping | Chuyển thử, đối soát và cutover | Không thể chốt số dư khi chưa rõ cách ánh xạ. |
| Baseline cấu hình và release candidate | SIT/UAT/regression | Người thử phải biết chính xác phiên bản được kiểm tra. |
| UAT và migration rehearsal đạt | Cutover readiness | Chưa đủ bằng chứng thì không thể go-live an toàn. |
| Runbook, quyền và đào tạo | Hypercare và vận hành chính thức | Đội tiếp nhận phải có năng lực xử lý sự cố. |

### 10.1. Quản lý đường găng và phụ thuộc ngoài nhóm

Không phải deliverable nào cũng có thể chạy song song. Nếu một nhóm chưa chốt API contract, nhóm tích hợp có thể xây prototype nhưng không thể xác nhận đầy đủ SIT. Nếu dữ liệu chủ chưa được phê duyệt, nhóm migration có thể thử mapping trên bản mẫu nhưng chưa thể ký đối soát.

Kế hoạch nên phân biệt:

- **Có thể bắt đầu:** đủ đầu vào để làm thử mà chưa cam kết baseline.
- **Có thể tích hợp:** các giao diện, dữ liệu và phiên bản liên quan đã có hợp đồng phù hợp.
- **Có thể nghiệm thu:** tiêu chí, môi trường, quyền và dữ liệu đủ đại diện.
- **Có thể chuyển production:** tất cả gate và điều kiện vận hành đã được chấp thuận.

Ghi rõ trạng thái phụ thuộc thay vì đánh dấu tất cả là “in progress” khiến người xem không biết nhóm đang chờ quyết định hay đang thực sự tạo ra kết quả.

## 11. Lập backlog và quản trị vòng lặp

Với nhóm cấu hình, tích hợp và extension, backlog nên mô tả **giá trị nghiệp vụ hoặc rủi ro được xử lý**, không chỉ liệt kê thao tác kỹ thuật.

Ví dụ:

| Mã | Hạng mục backlog | Tiêu chí hoàn thành |
|---|---|---|
| B-01 | Là key user kho, tôi cần nhận trạng thái đơn đã giải phóng từ bán hàng | Mã đơn, dòng hàng, số lượng và trạng thái xuất hiện đúng; thử mất kết nối và retry. |
| B-02 | Là kế toán phải trả, tôi cần phát hiện hóa đơn vượt lượng đã nhận | Chênh lệch hiện đúng, hồ sơ bị giữ theo quy tắc và có người xử lý. |
| B-03 | Là quản trị dữ liệu, tôi cần nhập mã hàng theo mapping đã duyệt | Không tạo mã trùng, UOM/kho đúng, báo lỗi theo dòng và đối soát được. |
| B-04 | Là trưởng bộ phận, tôi cần phân quyền duyệt theo ngưỡng | Người đúng quyền duyệt được; người sai quyền và tự duyệt bị từ chối theo SoD. |

### 11.1. Nhịp vòng lặp mẫu

Một vòng lặp hai tuần **có thể** gồm:

- **Đầu vòng:** chọn mục tiêu, xác nhận yêu cầu, phụ thuộc, dữ liệu, role và tiêu chí chấp nhận.
- **Trong vòng:** cấu hình/phát triển, review thiết kế, kiểm thử từng phần và cập nhật tài liệu.
- **Giữa/cuối vòng:** demo bằng kịch bản đã thống nhất, thu phản hồi, ghi bằng chứng và vấn đề.
- **Kết thúc:** xác nhận đầu ra nào đạt, đầu ra nào còn mở, tác động đến SIT/UAT và release kế tiếp.

Độ dài hai tuần chỉ là ví dụ; chọn nhịp theo thời gian người dùng, mức độ phụ thuộc và tốc độ có thể kiểm chứng kết quả. Nếu key user chỉ tham gia được mỗi tháng một lần, có thể tổ chức mốc workshop phù hợp nhưng vẫn giữ việc kiểm thử kỹ thuật thường xuyên giữa các mốc.

### 11.2. Definition of Ready và Definition of Done

**Điều kiện sẵn sàng (Definition of Ready)** có thể yêu cầu: mục tiêu rõ, chủ nghiệp vụ được chỉ định, dữ liệu và môi trường sẵn sàng, phụ thuộc đã xác định, tiêu chí chấp nhận đủ cụ thể.

**Điều kiện hoàn thành (Definition of Done)** có thể yêu cầu: cấu hình/mã được quản lý phiên bản, kiểm thử phù hợp đạt, quyền và lỗi được kiểm tra, tài liệu cập nhật, bằng chứng lưu và chủ nghiệp vụ xem xét.

Không được coi một deliverable đã “Done” chỉ vì developer đã hoàn thành code hoặc consultant đã trình diễn. Trạng thái hoàn thành phải phản ánh **mức chấp nhận đã thống nhất**.

## 12. Quản lý migration theo vòng lặp nhưng cutover theo kế hoạch

Chuyển đổi dữ liệu là nhóm deliverable điển hình cần kết hợp:

- **Lặp nhiều vòng:** trích xuất, làm sạch, mapping, tải thử, đối soát, phân tích lỗi, sửa và thử lại.
- **Theo pha dữ liệu:** master data, số dư, đơn mở, giao dịch đang xử lý và lịch sử theo phạm vi được phê duyệt.
- **Cổng trước production:** chủ dữ liệu/kế toán/kho ký xác nhận kết quả, nguồn chính thức và thời điểm chốt.
- **Cutover có trình tự:** khóa dữ liệu nguồn, trích xuất cuối, nạp, đối soát, quyết định go/no-go và xử lý ngoại lệ.

### 12.1. Ví dụ các vòng migration rehearsal

| Vòng | Mục tiêu | Bằng chứng cần đạt |
|---|---|---|
| **Mock 1** | Kiểm tra khả năng trích xuất, cấu trúc mapping và trường bắt buộc | Tỷ lệ bản ghi đọc được, danh sách lỗi, trường chưa ánh xạ |
| **Mock 2** | Làm sạch và sửa quy tắc mapping | Mã trùng giảm, UOM và kho đúng, tổng số lượng/giá trị đối chiếu |
| **Mock 3** | Chuyển dữ liệu mở và thử quan hệ chứng từ | Đơn mua/đơn bán/phiếu nhận/hóa đơn liên kết đúng, trạng thái không sai |
| **Mock cuối** | Diễn tập gần điều kiện cutover thật, đo thời gian và phân công | Thời gian trích xuất/nạp/đối soát, lỗi tồn, người xác nhận, quyết định giả lập |

Một mock đạt không đảm bảo dữ liệu production cuối cùng không thay đổi. Cần quy định **delta từ lần trích xuất cuối**, khóa giao dịch hoặc cơ chế đồng bộ, người chịu trách nhiệm và đối soát cuối.

## 13. Kiểm thử và nghiệm thu theo cấp độ

Làm việc theo vòng lặp không thay thế việc kiểm thử toàn luồng. Cần có nhiều lớp:

| Cấp kiểm thử | Thời điểm/cách dùng | Mục tiêu |
|---|---|---|
| **Kiểm tra cấu hình/đơn vị** | Trong mỗi vòng | Tham số, công thức, vai trò và logic đơn lẻ hoạt động đúng. |
| **SIT** | Theo release và khi tích hợp thay đổi | Dữ liệu/trạng thái đi đúng giữa ERP, WMS, CRM, ngân hàng hoặc hệ thống khác. |
| **UAT** | Theo quy trình và pha rollout | Người dùng xác nhận tình huống thực tế, quyền, ngoại lệ và kết quả. |
| **Regression** | Sau sửa lỗi, đổi cấu hình, nâng phiên bản hoặc extension | Luồng đã đạt trước đó không bị hỏng. |
| **Performance/security/recovery test** | Theo rủi ro và yêu cầu phi chức năng | Năng lực, quyền, bảo vệ dữ liệu và phục hồi đạt điều kiện đã duyệt. |
| **Cutover rehearsal** | Trước mỗi wave | Trình tự, thời gian, trách nhiệm, dữ liệu và quyết định go/no-go có thể thực hiện. |

### 13.1. Cổng ra khỏi một pha

Một pha chỉ nên chuyển sang go-live khi tối thiểu có:

- Phạm vi và quy trình đầu–cuối được chốt; các gap trọng yếu có quyết định.
- SIT và UAT đạt tiêu chí đã phê duyệt; lỗi nghiêm trọng có phương án và người chấp nhận rủi ro nếu còn.
- Dữ liệu nguồn/đích, số dư, tồn và chứng từ mở được đối soát bởi chủ dữ liệu/nghiệp vụ.
- Quyền và SoD được kiểm thử trên vai trò đại diện.
- Tích hợp, giám sát, hàng đợi lỗi, retry và đối soát có owner.
- Người dùng được đào tạo; key user, người thay BAU và đội hỗ trợ sẵn sàng.
- Cutover đã diễn tập; backup/restore, phương án rollback hoặc phục hồi được xác định theo kiến trúc.
- Runbook, lịch trực, đầu mối liên hệ và tiêu chí hypercare được chốt.
- Người có thẩm quyền ra quyết định go/no-go đã xem bằng chứng và rủi ro tồn.

Nếu một điều kiện bắt buộc chưa đạt, cần **hoãn, thu hẹp phạm vi hoặc xin quyết định ngoại lệ đúng thẩm quyền**; không đổi tên trạng thái thành “đạt có điều kiện” để vượt gate.

## 14. Quản trị thay đổi và tránh lệch baseline

Trong dự án kết hợp, cấu hình có thể được cập nhật thường xuyên. Để tránh nhóm kiểm thử một phiên bản còn nhóm cutover triển khai phiên bản khác:

- Mỗi release có ID, phiên bản, danh sách thay đổi và phụ thuộc.
- Cấu hình quan trọng có người sở hữu, bản ghi thay đổi và cách chuyển giữa môi trường.
- Mã extension có repository/tag, review và dependency rõ.
- Dữ liệu test có mã bộ dữ liệu và thời điểm chốt.
- Test case liên kết với yêu cầu, cấu hình và phiên bản.
- Có quy tắc **change freeze** trước cutover và quy trình xử lý thay đổi khẩn cấp.
- Nếu thay đổi ảnh hưởng quy trình, quyền, dữ liệu hoặc tích hợp đã nghiệm thu, đánh giá regression và chạy lại test liên quan.

Không nên để một nhóm sửa trực tiếp production để “chữa nhanh” rồi không cập nhật cấu hình nguồn. Mọi thay đổi khẩn cấp phải có người phê duyệt, ghi nhận, kiểm thử sau thay đổi và đưa về baseline được quản lý.

## 15. Quản lý nguồn lực và lịch theo cách làm đã chọn

Cách làm không chỉ là sơ đồ công việc; nó còn phụ thuộc **thời gian thực tế của người dùng nghiệp vụ** và năng lực nhóm kỹ thuật.

### 15.1. Nguồn lực theo pha

Các vai trò thường tăng tải ở thời điểm khác nhau:

- Chủ quy trình: khảo sát, quyết định TO-BE, duyệt gap và nghiệm thu.
- Key user: workshop, chuẩn bị dữ liệu, UAT, đào tạo và hypercare.
- Chủ dữ liệu: làm sạch, mapping, chuyển thử và đối soát.
- IT/tích hợp: môi trường, API, quyền, SIT, giám sát và hỗ trợ.
- Đội vận hành: nhận runbook, quyền, cảnh báo, backup và sự cố.
- Quản lý trực tiếp: giải phóng BAU, người thay thế và lịch cao điểm.

Không phân bổ 20% FTE cho key user suốt 12 tháng rồi mặc định đủ. Nhu cầu có thể tăng mạnh ở UAT, migration rehearsal và cutover. Kế hoạch phải nêu **giờ theo tuần, đầu ra, người thay BAU và quản lý xác nhận**.

### 15.2. Cân bằng nhịp vòng lặp với lịch người dùng

- Gom các quyết định liên quan vào workshop có chuẩn bị, thay vì mời người dùng vào nhiều buổi demo rời rạc.
- Gửi dữ liệu/kịch bản trước để người tham gia chuẩn bị.
- Chỉ yêu cầu key user xác nhận phần thuộc chuyên môn của họ; không yêu cầu mọi vai trò dự mọi buổi.
- Đặt lịch phản hồi và thời hạn quyết định; ghi người thay/ủy quyền khi vắng.
- Dự trù thời gian xử lý lỗi và kiểm thử lại, không chỉ thời lượng demo.

Nếu thiếu người ra quyết định, vòng lặp có thể tạo nhiều bản thử nhưng không tạo được baseline đã duyệt. Đây là rủi ro tiến độ cần quản lý như một phụ thuộc.

## 16. Theo dõi hiệu quả của cách làm

Không chỉ đo số sprint hoàn thành hoặc số module đã cài. Theo dõi các chỉ số phản ánh **kết quả và khả năng chuyển tiếp**:

| Chỉ số | Cách đọc | Hành động khi lệch |
|---|---|---|
| Tỷ lệ deliverable được chấp nhận đúng hạn | Đầu ra đạt tiêu chí so với đầu ra đến hạn | Rà phụ thuộc, độ hạt và nguồn lực; không chỉ tăng số buổi họp. |
| Tuổi của quyết định/gap đang mở | Thời gian từ khi ghi nhận đến khi có quyết định | Leo thang đúng cấp, bổ sung người quyết định hoặc bằng chứng. |
| Tỷ lệ lỗi quay lại/regression | Lỗi mới làm hỏng chức năng đã đạt | Cải thiện baseline, review và test tự động/hồi quy. |
| Tỷ lệ hoàn thành test theo phạm vi | Coverage của kịch bản trọng yếu, ngoại lệ và role | Bổ sung kiểm thử, điều chỉnh release gate. |
| Tỷ lệ đối soát dữ liệu đạt | Số lượng/giá trị/trạng thái và sai lệch được xử lý | Sửa mapping/nguồn; không chuyển production khi sai lệch trọng yếu chưa được chấp nhận. |
| Sẵn sàng của đơn vị theo wave | Dữ liệu, người dùng, quyền, thiết bị, hỗ trợ và tích hợp | Dời wave hoặc tách phạm vi khi điều kiện chưa đạt. |
| Tỷ lệ sự cố sau go-live | Số và mức độ lỗi trong hypercare theo giao dịch | Xem lại chất lượng UAT, đào tạo, dữ liệu và thiết kế kiểm soát. |
| Thời gian ổn định sau go-live | Thời gian đến khi đạt ngưỡng hỗ trợ/hoạt động đã định nghĩa | Chỉ mở wave tiếp theo khi đạt tiêu chí ổn định đã duyệt. |

Chỉ số cần có **định nghĩa, mẫu số, kỳ đo, nguồn dữ liệu, owner và ngưỡng hành động**. Không so sánh tỷ lệ lỗi giữa các wave nếu phạm vi, khối lượng và độ phức tạp rất khác nhau mà không phân tổ.

### 16.1. Dấu hiệu cần đổi cách làm

- Vòng lặp liên tiếp kết thúc nhưng yêu cầu vẫn thay đổi vì chưa có chủ quyết định hoặc tiêu chí chấp nhận.
- Các nhóm làm song song tạo nhiều baseline không tương thích.
- Một pha bị chia quá rộng, quá nhiều quy trình xuyên đơn vị phải đồng bộ tạm.
- Một deliverable có rủi ro cao đang được xử lý như prototype nhưng đã bị đưa vào production.
- Tỷ lệ làm lại tăng do không có dữ liệu/role/test đủ đại diện.
- Pilot đạt nhưng template không thể tái sử dụng vì khác biệt giữa đơn vị chưa được khảo sát.
- Key user không đủ thời gian phản hồi, khiến backlog tồn đọng và quyết định bị chậm.

Thay đổi cách làm cần được ghi vào kế hoạch: phạm vi ảnh hưởng, lý do, nguồn lực, mốc mới, test và người duyệt. Không tự chuyển một wave production sang cách triển khai thiếu gate chỉ để giữ ngày go-live.

## 17. Bài tập thực hành: chọn cách làm cho năm nhóm deliverable

### Đề bài

Một doanh nghiệp giả định triển khai ERP cho trụ sở và **4 chi nhánh** trong 9 tháng. Có năm nhóm deliverable:

| Nhóm | Đặc điểm |
|---|---|
| **A – Mô hình công ty, kho, mã hàng và quyền** | Ảnh hưởng tất cả đơn vị; sai thiết kế gây lỗi migration và phân quyền; chủ dữ liệu/chủ quy trình có thể phê duyệt theo mốc. |
| **B – Workflow mua hàng và nhận hàng** | Nhiều ngoại lệ chưa rõ; key user có thể tham gia workshop hai tuần một lần và xem demo trên dữ liệu giả lập. |
| **C – Tích hợp ERP–WMS** | Phụ thuộc API hai hệ thống; có thể dựng lát cắt đơn hàng/phiếu xuất và thử retry trong SIT; lỗi giao dịch có thể gây trùng tồn. |
| **D – Chuyển dữ liệu tồn và đơn mở** | Dữ liệu nguồn có nhiều lỗi; cần làm sạch và đối soát nhiều vòng; cutover phải thực hiện theo một lịch đã chốt. |
| **E – Đào tạo và go-live bốn chi nhánh** | Nội dung phụ thuộc quy trình đã ổn định; mỗi chi nhánh có lịch BAU khác nhau; không thể chuyển cả bốn cùng ngày. |

**Yêu cầu:**

1. Đề xuất cách tổ chức chính cho từng nhóm A–E: theo pha/mốc, theo vòng lặp hoặc kết hợp. Giải thích lý do.
2. Xác định ít nhất **ba phụ thuộc** giữa các nhóm và thứ tự cần xử lý.
3. Đề xuất lộ trình 9 tháng ở mức pha/wave, chỉ ra hoạt động lặp bên trong.
4. Nêu ít nhất **năm điều kiện go-live** cho mỗi wave và một chỉ số để quyết định có nên mở wave kế tiếp.
5. Chỉ ra rủi ro nếu nhóm chuyển dữ liệu dùng vòng lặp liên tục nhưng không khóa baseline trước cutover.

### Tự đối chiếu

Một phương án hợp lý:

| Nhóm | Cách làm đề xuất | Lý do và gate |
|---|---|---|
| **A** | Theo mốc thiết kế/phê duyệt, có prototype và rà soát lặp trước khi chốt | Mô hình tổ chức, mã và quyền là nền tảng cho nhiều nhóm; cần chủ dữ liệu/quy trình ký. |
| **B** | Vòng lặp workshop hai tuần, mỗi vòng xử lý một nhóm tình huống | Yêu cầu chưa rõ và người dùng có thể phản hồi thường xuyên; chốt TO-BE/ngoại lệ trước baseline. |
| **C** | Kết hợp vòng lặp kỹ thuật theo lát cắt với gate hợp đồng API/SIT | Có thể thử sớm giao dịch, nhưng phải giữ kiểm soát retry, trùng và đối soát trước release. |
| **D** | Nhiều vòng migration rehearsal, sau đó cutover theo trình tự cố định | Chất lượng dữ liệu cần học qua nhiều lần; dữ liệu production cuối phải khóa và được chủ thể chấp nhận. |
| **E** | Đào tạo theo vai trò và rollout theo wave | Mỗi chi nhánh cần sẵn sàng riêng; không mở đơn vị khi quy trình, dữ liệu, key user và hỗ trợ chưa đạt. |

Phụ thuộc có thể gồm:

1. **A → D:** mô hình kho, UOM, mã hàng và công ty phải rõ để mapping dữ liệu đúng.
2. **A → C:** mã quy chiếu, cấu trúc kho và vai trò cần ổn định để định nghĩa API/định tuyến.
3. **B → C:** trạng thái và quy tắc nhận hàng phải được chốt để tích hợp gửi đúng sự kiện.
4. **B/C/D → E:** quy trình, tích hợp và dữ liệu cần đủ sẵn sàng trước UAT/đào tạo/go-live.
5. **B và A → kiểm thử quyền:** workflow và ma trận quyền phải được duyệt trước khi ký kết quả UAT.

Lộ trình 9 tháng minh họa:

| Thời gian | Pha | Hoạt động lặp và cổng |
|---|---|---|
| **Tháng 1–2** | Nền tảng | Chốt A theo workshop/review; bắt đầu B bằng các vòng demo; định nghĩa API và dữ liệu. Gate: kiến trúc, mô hình dữ liệu, quyền nền được duyệt. |
| **Tháng 3–4** | Pilot tại trụ sở + 1 chi nhánh | Lặp cấu hình B, tích hợp C theo lát cắt, mock migration D; SIT/UAT và diễn tập. Gate: dữ liệu, quyền, test và cutover đạt. |
| **Tháng 5** | Ổn định pilot | Hypercare, sửa lỗi theo backlog, cập nhật template, hoàn thiện tài liệu và đào tạo. Gate: đạt ngưỡng ổn định đã phê duyệt. |
| **Tháng 6–7** | Wave 2: 2 chi nhánh | Tái sử dụng template, xử lý khác biệt bằng vòng lặp; migration rehearsal riêng; kiểm thử regression và UAT. |
| **Tháng 8** | Wave 3: chi nhánh còn lại | Chuẩn bị dữ liệu/người dùng, thử khác biệt địa phương, cutover theo lịch và go/no-go riêng. |
| **Tháng 9** | Ổn định và bàn giao | Hypercare, đối soát cuối, chuyển runbook/quyền và trách nhiệm cho vận hành. |

Điều kiện go-live mỗi wave có thể gồm:

- Phạm vi, quy trình và người chịu trách nhiệm đã chốt.
- SIT/UAT đạt; lỗi nghiêm trọng được xử lý hoặc có quyết định rủi ro đúng thẩm quyền.
- Dữ liệu chủ, tồn, số dư và đơn mở được đối soát.
- Vai trò, quyền và SoD được thử trên tài khoản đại diện.
- API, giám sát lỗi, retry, chống trùng và đối soát có owner.
- Người dùng/key user được đào tạo; BAU có người thay và lịch hỗ trợ.
- Cutover đã diễn tập, backup/restore và phương án phục hồi được xác định.
- Ban có thẩm quyền đã xem bằng chứng và ra quyết định go/no-go.

Một chỉ số quyết định mở wave tiếp theo có thể là **số sự cố nghiêm trọng còn mở và tỷ lệ giao dịch đầu–cuối hoàn tất đúng** trong thời gian hypercare, theo ngưỡng doanh nghiệp phê duyệt. Cần kết hợp thêm tồn lỗi, đối soát, mức sử dụng hỗ trợ và phản hồi người dùng; không dùng một chỉ số đơn lẻ để kết luận.

Nếu migration lặp liên tục mà không khóa baseline, dữ liệu dùng trong test có thể thay đổi giữa các nhóm; chứng từ đã chuyển bị nạp trùng; số dư và trạng thái đơn mở không còn truy vết được; đội cutover không biết bản nào là nguồn chính thức. Cần có mã mock, phiên bản mapping, snapshot dữ liệu, log lỗi và **baseline được chủ dữ liệu ký** trước đợt production.

## 18. Checklist phê duyệt kế hoạch rollout

Trước khi duyệt roadmap, hãy kiểm tra:

1. **Phạm vi:** từng pha/wave có đơn vị, quy trình, người dùng, dữ liệu và hệ thống liên quan rõ chưa?
2. **Deliverable:** mỗi đầu ra có owner, tiêu chí chấp nhận và bằng chứng chưa?
3. **Cách làm:** lý do chọn pha/lặp/kết hợp có căn cứ vào bất định, phụ thuộc, rủi ro và khả năng kiểm chứng không?
4. **Ranh giới:** chia pha có làm đứt quy trình đầu–cuối hoặc tạo hai nguồn dữ liệu không rõ chủ không?
5. **Phụ thuộc:** kiến trúc, master data, quyền, API, migration, SIT/UAT và đào tạo có thứ tự khả thi không?
6. **Baseline:** có version, release, cấu hình, dữ liệu test và quy tắc change freeze không?
7. **Nguồn lực:** chủ quy trình, key user, chủ dữ liệu, IT, vận hành và người thay BAU có đủ giờ theo tuần không?
8. **Kiểm thử:** có test đúng, sai, ngoại lệ, SoD, retry, đối soát và regression không?
9. **Migration:** có mock nhiều vòng, số liệu đối soát, người ký và kế hoạch chốt dữ liệu cuối không?
10. **Go-live:** mỗi wave có điều kiện go/no-go, người quyết định, cutover plan và phương án phục hồi không?
11. **Hypercare:** có SLA, owner lỗi, lịch trực, runbook và điều kiện ổn định trước wave tiếp theo không?
12. **Quản trị thay đổi:** thay đổi yêu cầu, cấu hình hoặc phiên bản có tác động đến test và rollout được đánh giá không?
13. **Đo lường:** chỉ số tiến độ, chất lượng, lỗi, dữ liệu, mức sẵn sàng và vận hành có định nghĩa/owner không?
14. **Bàn giao:** đội vận hành nhận quyền, tài liệu, cấu hình, giám sát và trách nhiệm đúng thời điểm không?

## Ghi nhớ

**Triển khai theo pha** xác định phạm vi và thứ tự đưa các đơn vị/quy trình vào sử dụng; **làm việc theo vòng lặp** giúp hoàn thiện deliverable qua các chu kỳ phản hồi và kiểm thử; **cách làm kết hợp** dùng từng phương thức ở đúng nơi, trong một kế hoạch có chung baseline và quản trị. Chọn cách làm theo **đặc tính deliverable, phụ thuộc, rủi ro, độ bất định và khả năng kiểm chứng**, không theo nhãn phương pháp chung cho toàn dự án. Dù làm theo vòng lặp, các mốc kiến trúc, dữ liệu, phân quyền, SIT/UAT, migration, cutover và go/no-go vẫn cần bằng chứng và người có thẩm quyền xác nhận. Mục tiêu là đưa ERP vào vận hành theo lộ trình có thể kiểm soát, học được từ từng đợt và bàn giao được cho đội vận hành.
