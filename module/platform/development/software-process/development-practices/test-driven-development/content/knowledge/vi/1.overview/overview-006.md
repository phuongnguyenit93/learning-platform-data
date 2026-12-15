# Phân biệt TDD với BDD và ATDD về mục đích và phạm vi

TDD, BDD và ATDD đều đưa việc kiểm thử vào sớm trong quá trình phát triển. Cả ba giúp nhóm phát hiện hiểu lầm và sai sót trước khi chúng trở nên tốn kém. Tuy nhiên, chúng hướng sự chú ý vào những câu hỏi khác nhau:

- **TDD (Test-Driven Development)** hỏi: *Mã cần có hành vi nào, và thiết kế nhỏ nhất nào giúp hành vi đó hoạt động đúng?*
- **BDD (Behavior-Driven Development)** hỏi: *Hệ thống cần thể hiện hành vi nào để người dùng và các bên liên quan cùng hiểu đúng?*
- **ATDD (Acceptance Test-Driven Development)** hỏi: *Những điều kiện nào phải được thỏa mãn để một yêu cầu được chấp nhận là hoàn thành?*

Có thể áp dụng cả ba trong cùng một nhóm và trên cùng một tính năng. Muốn chọn đúng cách tiếp cận, cần phân biệt mục đích, phạm vi, người tham gia và loại phản hồi mà mỗi cách tạo ra.

## 1. TDD: dùng kiểm thử để dẫn dắt mã và thiết kế

TDD là thực hành phát triển trong đó lập trình viên viết một kiểm thử tự động trước khi viết phần mã sản xuất tương ứng. Kiểm thử ban đầu phải thất bại vì hành vi chưa được cài đặt. Sau đó, lập trình viên viết lượng mã tối thiểu để kiểm thử thành công rồi cải thiện cấu trúc mà vẫn giữ toàn bộ kiểm thử chạy đạt.

Chu trình TDD thường được gọi là **Red–Green–Refactor**:

1. **Red – Đỏ:** viết một kiểm thử mô tả hành vi nhỏ tiếp theo và chạy để xác nhận nó thất bại vì đúng lý do dự kiến.
2. **Green – Xanh:** viết phần mã đơn giản nhất đủ làm kiểm thử thành công. Tránh thêm những khả năng chưa được yêu cầu.
3. **Refactor – Tái cấu trúc:** cải thiện tên, cấu trúc, cách chia trách nhiệm hoặc loại bỏ trùng lặp. Chạy lại kiểm thử sau mỗi thay đổi có ý nghĩa.

TDD chủ yếu phục vụ người phát triển và tập trung vào thiết kế, tính đúng đắn của các đơn vị mã hoặc thành phần kỹ thuật. Trong Java, JUnit thường được dùng để viết các kiểm thử này. Một kiểm thử tốt thể hiện điều kiện đầu vào, hành động và kết quả mong đợi; nó không nên phụ thuộc quá nhiều vào chi tiết triển khai nội bộ.

TDD thường được thực hiện ở mức hàm, lớp hoặc thành phần nhỏ, nên phản hồi có thể đến trong vài giây. Khi mã phụ thuộc vào cơ sở dữ liệu, đồng hồ, dịch vụ mạng hoặc hệ thống bên ngoài, lập trình viên có thể dùng **test double** như stub, fake hoặc mock để kiểm soát phụ thuộc và giữ kiểm thử nhanh, ổn định. Cần chọn loại test double theo mục đích: stub cung cấp dữ liệu trả về, fake mô phỏng một phiên bản đơn giản có thể hoạt động, còn mock thường xác minh tương tác cụ thể.

Kiểm thử trường hợp biên cũng quan trọng trong TDD. Ngoài trường hợp thông thường, hãy xem xét giá trị nhỏ nhất và lớn nhất, dữ liệu rỗng, giá trị ngay dưới hoặc ngay trên ngưỡng, đầu vào không hợp lệ và các tình huống lỗi của phụ thuộc. Những trường hợp này giúp làm rõ hợp đồng của mã trước khi thiết kế bị cố định.

TDD không đồng nghĩa với việc chỉ viết unit test. Có thể áp dụng tư duy kiểm thử trước ở những mức khác, nhưng trong thực hành hằng ngày, TDD thường gắn với vòng phản hồi nhỏ của lập trình viên.

## 2. BDD: mô tả hành vi bằng ngôn ngữ chung

BDD phát triển từ các ý tưởng của TDD và mở rộng cuộc trao đổi về kiểm thử sang hành vi mà người dùng hoặc nghiệp vụ quan tâm. Trọng tâm của BDD là giúp người làm sản phẩm, chuyên gia nghiệp vụ, lập trình viên và kiểm thử viên hiểu cùng một điều khi nói về một tính năng.

Thay vì bắt đầu bằng câu hỏi một lớp cần gọi phương thức nào, nhóm bắt đầu bằng ví dụ cụ thể về hành vi quan sát được: điều kiện ban đầu là gì, người dùng hoặc hệ thống thực hiện điều gì, và kết quả có thể quan sát là gì. Cách diễn đạt phổ biến là **Given–When–Then**:

- **Given (Cho trước):** bối cảnh hoặc điều kiện ban đầu.
- **When (Khi):** hành động hoặc sự kiện xảy ra.
- **Then (Thì):** kết quả quan sát được mà nhóm mong đợi.

Ví dụ, với quy tắc giảm giá cho đơn hàng:

~~~gherkin
Feature: Giảm giá cho đơn hàng đủ điều kiện

  Scenario: Đơn hàng đạt ngưỡng giảm giá
    Given tổng tiền hàng là 1.000.000 VND
    When hệ thống tính số tiền phải trả
    Then số tiền phải trả là 900.000 VND

  Scenario: Đơn hàng thấp hơn ngưỡng giảm giá
    Given tổng tiền hàng là 999.999 VND
    When hệ thống tính số tiền phải trả
    Then số tiền phải trả là 999.999 VND
~~~

Các ví dụ như vậy làm lộ ra những điểm cần thống nhất: ngưỡng có bao gồm giá trị bằng ngưỡng không, giảm giá áp dụng trước hay sau thuế, cách làm tròn ra sao, và đơn hàng có giá trị âm được xử lý thế nào. Nhóm có thể trao đổi và giải quyết các câu hỏi này trước khi viết mã.

BDD thường dùng ngôn ngữ gần với nghiệp vụ và mô hình hóa hành vi của một tính năng, quy tắc hoặc luồng người dùng. Tuy nhiên, BDD không bị giới hạn ở kiểm thử giao diện hay kiểm thử chấp nhận. Nhóm có thể dùng ví dụ hành vi để định hướng kiểm thử ở nhiều mức, miễn là ví dụ vẫn mô tả hành vi có ý nghĩa.

Gherkin là một cách biểu diễn phổ biến, nhưng **BDD không phải tên của một cú pháp hay một công cụ**. Viết các tệp Given–When–Then mà không có trao đổi để làm rõ hành vi thì chưa tạo ra đầy đủ giá trị của BDD. Các kịch bản có thể được tự động hóa bằng công cụ như Cucumber JVM, hoặc được dùng như ví dụ thống nhất để kiểm thử thủ công. Tự động hóa chỉ có ích khi kịch bản ổn định, có giá trị và chi phí bảo trì hợp lý.

## 3. ATDD: xác định điều kiện chấp nhận trước khi triển khai

ATDD là thực hành trong đó nhóm cùng xác định các kiểm thử chấp nhận trước khi bắt đầu triển khai yêu cầu. Những kiểm thử này diễn đạt bằng chứng cần có để xác nhận một câu chuyện người dùng, tính năng hoặc yêu cầu nghiệp vụ đáp ứng điều đã thống nhất.

ATDD thường có sự tham gia của ba góc nhìn:

- **Nghiệp vụ hoặc chủ sản phẩm:** giải thích giá trị cần đạt, quy tắc và giới hạn của yêu cầu.
- **Lập trình viên:** làm rõ khả năng kỹ thuật, phụ thuộc, dữ liệu và các tình huống cần xử lý.
- **Kiểm thử viên:** đặt câu hỏi về điều kiện, trường hợp biên, rủi ro và cách quan sát kết quả.

Nhóm có thể tổ chức cuộc trao đổi này theo cách gọi phổ biến là *Three Amigos*. Mục tiêu là tìm ra ví dụ đủ cụ thể để mọi người thống nhất tiêu chí chấp nhận trước khi viết mã. Kiểm thử chấp nhận có thể là kịch bản tự động, kiểm tra qua giao diện/API, ví dụ dữ liệu hoặc danh sách bước kiểm tra thủ công. ATDD không bắt buộc dùng một ngôn ngữ hay framework nhất định.

Với quy tắc giảm giá ở ví dụ trên, nhóm có thể thống nhất các tiêu chí chấp nhận như sau:

| Mã | Điều kiện | Kết quả chấp nhận |
|---|---|---|
| AC1 | Tổng tiền hàng bằng 1.000.000 VND | Được giảm 10%; phải trả 900.000 VND |
| AC2 | Tổng tiền hàng bằng 999.999 VND | Không được giảm; phải trả 999.999 VND |
| AC3 | Tổng tiền hàng bằng 1.000.001 VND | Được giảm 10%; cách làm tròn phải theo quy tắc đã thống nhất |
| AC4 | Tổng tiền hàng âm | Bị từ chối hoặc được xử lý theo quy tắc nghiệp vụ đã thống nhất |

AC3 và AC4 cho thấy vì sao việc viết tiêu chí trước khi triển khai có ích: nhóm phải quyết định cách làm tròn và xử lý dữ liệu không hợp lệ thay vì để mỗi thành viên tự suy đoán. Nếu quy tắc làm tròn chưa được xác nhận, tiêu chí đó vẫn cần được làm rõ trước khi xem tính năng là đạt.

Phạm vi ATDD thường ở mức câu chuyện người dùng, tính năng hoặc yêu cầu có thể được chủ sản phẩm chấp nhận. Nó kết nối yêu cầu với bằng chứng hoàn thành. Kiểm thử chấp nhận có thể kiểm tra toàn bộ hệ thống hoặc một phần tích hợp đủ để chứng minh kết quả nghiệp vụ; nó không nhất thiết kiểm tra từng hàm hay từng dòng mã.

ATDD không có nghĩa là đợi đến cuối dự án mới kiểm thử chấp nhận. Từ “test-driven” nhấn mạnh rằng nhóm định nghĩa cách xác nhận yêu cầu trước khi triển khai, sau đó dùng các kiểm thử hoặc ví dụ đó để theo dõi tiến độ và xác nhận kết quả.

## 4. So sánh mục đích và phạm vi

| Khía cạnh | TDD | BDD | ATDD |
|---|---|---|---|
| Mục đích chính | Dẫn dắt mã và thiết kế bằng phản hồi từ kiểm thử | Tạo hiểu biết chung về hành vi của hệ thống | Thống nhất điều kiện để chấp nhận yêu cầu |
| Câu hỏi trọng tâm | Đơn vị mã cần làm gì và thiết kế ra sao? | Hệ thống phải thể hiện hành vi nào trong một bối cảnh? | Cần chứng minh điều gì để yêu cầu được chấp nhận? |
| Phạm vi thường gặp | Hàm, lớp, thành phần hoặc một quy tắc nhỏ | Hành vi, quy tắc nghiệp vụ, tính năng hoặc luồng người dùng | Câu chuyện người dùng, tính năng hoặc yêu cầu nghiệp vụ |
| Người tham gia chính | Lập trình viên | Nghiệp vụ, chủ sản phẩm, lập trình viên, kiểm thử viên | Chủ sản phẩm/nghiệp vụ, lập trình viên, kiểm thử viên |
| Đầu ra thường thấy | Unit test và mã được phát triển theo Red–Green–Refactor | Ví dụ hành vi, kịch bản và ngôn ngữ chung | Tiêu chí chấp nhận và kiểm thử chấp nhận |
| Phản hồi nổi bật | Nhanh, gần với mã đang viết | Làm rõ cách hiểu hành vi giữa các vai trò | Xác nhận yêu cầu có đáp ứng điều kiện chấp nhận hay không |
| Công cụ thường gặp | JUnit và thư viện kiểm thử của ngôn ngữ | Gherkin, Cucumber hoặc ví dụ được ghi nhận theo cách khác | Bảng ví dụ, kịch bản chấp nhận, công cụ tự động hoặc kiểm tra thủ công |

Bảng trên mô tả trọng tâm thường gặp, không phải ranh giới cứng. TDD có thể kiểm thử ở mức cao hơn unit test; BDD có thể mô tả hành vi ở nhiều mức; ATDD có thể tự động hóa bằng cùng công cụ mà nhóm dùng cho BDD.

## 5. Mối quan hệ giữa BDD và ATDD

BDD và ATDD thường gần nhau vì cả hai đều dùng ví dụ cụ thể để làm rõ yêu cầu trước khi hoàn thiện tính năng. Một kịch bản Given–When–Then có thể đồng thời là ví dụ BDD và kiểm thử chấp nhận ATDD nếu:

- Kịch bản được xây dựng qua trao đổi giữa các vai trò liên quan.
- Nội dung mô tả kết quả nghiệp vụ có thể quan sát và được các bên thống nhất.
- Nhóm dùng nó làm tiêu chí để xác định yêu cầu đã đạt hay chưa.

Dù vậy, hai khái niệm nhấn mạnh những điều khác nhau. **BDD nhấn mạnh cách khám phá, diễn đạt và trao đổi về hành vi. ATDD nhấn mạnh việc xác định kiểm thử chấp nhận trước khi triển khai.** BDD có thể được dùng để làm rõ một quy tắc nội bộ hoặc hành vi ở mức thành phần, ngay cả khi đó không phải tiêu chí nghiệm thu của một câu chuyện người dùng. ATDD có thể dùng bảng ví dụ, checklist hoặc mã kiểm thử mà không cần Gherkin.

Vì thế, không nên chỉ dựa vào việc một nhóm có dùng Given–When–Then để kết luận nhóm đang thực hành đầy đủ cả BDD lẫn ATDD. Cần xem ai cùng xây dựng kịch bản, kịch bản phục vụ mục đích gì và nhóm dùng kết quả đó ở giai đoạn nào.

## 6. Kết hợp ba cách tiếp cận trong một tính năng

Ba cách tiếp cận có thể bổ sung cho nhau theo một luồng làm việc như sau:

1. **Làm rõ yêu cầu bằng ATDD:** trước khi triển khai, chủ sản phẩm, lập trình viên và kiểm thử viên xác định tiêu chí chấp nhận. Với ví dụ giảm giá, họ thống nhất ngưỡng, cách tính, làm tròn và dữ liệu không hợp lệ.
2. **Khám phá hành vi bằng BDD:** nhóm diễn đạt các ví dụ theo ngôn ngữ nghiệp vụ, xem xét các tình huống thành công, thất bại và trường hợp biên. Những ví dụ này giúp mọi người hiểu giống nhau về kết quả mong đợi.
3. **Phát triển bên trong bằng TDD:** lập trình viên chuyển từng quy tắc nhỏ thành kiểm thử JUnit, chạy theo Red–Green–Refactor và cải thiện thiết kế khi các kiểm thử vẫn đạt.
4. **Xác nhận ở các mức phù hợp:** chạy unit test để nhận phản hồi nhanh, sau đó chạy kiểm thử tích hợp hoặc chấp nhận cần thiết để xác nhận hành vi của tính năng. Nếu một tiêu chí chấp nhận chưa đạt, nhóm quay lại làm rõ hoặc sửa phần liên quan.

Ví dụ, tiêu chí AC1 có thể được kiểm tra ở mức chấp nhận bằng một luồng tính tiền hoàn chỉnh. Bên trong luồng đó, lớp chính sách giảm giá có thể được kiểm tra bằng JUnit. Nếu lớp này phụ thuộc vào dịch vụ bên ngoài, test double giúp cô lập quy tắc tính toán. Các kiểm thử đơn vị bổ sung xác nhận giá trị ngay dưới ngưỡng, ngay trên ngưỡng và đầu vào không hợp lệ theo quy tắc đã thống nhất.

Không nhất thiết phải tạo một kiểm thử tự động riêng cho mọi cách diễn đạt ở mọi tầng. Hãy đặt kiểm thử chi tiết gần với mã để phản hồi nhanh, còn kiểm thử chấp nhận tập trung vào những kết quả nghiệp vụ quan trọng. Tránh lặp lại toàn bộ cùng một tập khẳng định qua nhiều tầng vì điều đó làm bộ kiểm thử chậm và tốn công bảo trì.

## 7. Chọn cách tiếp cận theo vấn đề cần giải quyết

- **Chọn TDD** khi cần phát triển hoặc sửa một quy tắc trong mã, kiểm soát hồi quy, làm rõ hợp đồng của hàm/lớp hoặc cải thiện thiết kế trong khi vẫn có phản hồi nhanh.
- **Chọn BDD** khi yêu cầu còn mơ hồ, nhiều vai trò đang hiểu khác nhau về một hành vi, hoặc nhóm cần diễn đạt quy tắc bằng ví dụ dễ trao đổi.
- **Chọn ATDD** khi cần thống nhất điều kiện hoàn thành của một yêu cầu, xác định bằng chứng nghiệm thu và giảm tranh cãi về việc tính năng đã đáp ứng mong đợi hay chưa.

Một dấu hiệu thực tế để phân biệt là nhìn vào đầu ra. Nếu đầu ra chính là các kiểm thử nhỏ dẫn dắt cấu trúc mã, đó là trọng tâm TDD. Nếu đầu ra chính là các ví dụ hành vi tạo ngôn ngữ chung, đó là trọng tâm BDD. Nếu đầu ra chính là các điều kiện hoặc kiểm thử dùng để quyết định yêu cầu được chấp nhận, đó là trọng tâm ATDD.

## 8. Những nhầm lẫn thường gặp

**“TDD chỉ là viết unit test.”** Unit test là hình thức phổ biến của TDD, nhưng điểm cốt lõi là viết kiểm thử trước, quan sát thất bại, triển khai tối thiểu và tái cấu trúc theo chu trình. Viết nhiều unit test sau khi mã đã hoàn tất không tự động trở thành TDD.

**“BDD chỉ là viết Given–When–Then.”** Cú pháp giúp trình bày kịch bản rõ ràng, nhưng giá trị của BDD đến từ việc các bên cùng khám phá hành vi và thống nhất ví dụ. Một tệp Gherkin do một người tự viết mà không kiểm chứng cách hiểu của nhóm có thể chỉ là tài liệu kiểm thử.

**“ATDD là kiểm thử thủ công ở cuối dự án.”** ATDD bắt đầu bằng việc xác định kiểm thử chấp nhận trước khi triển khai. Kiểm thử có thể được tự động hóa hoặc thực hiện thủ công, nhưng điều kiện chấp nhận cần được làm rõ từ sớm.

**“BDD và ATDD là hai tên gọi hoàn toàn giống nhau.”** Chúng có thể dùng chung kịch bản, nhưng BDD tập trung vào trao đổi và mô hình hóa hành vi, còn ATDD tập trung vào tiêu chí và kiểm thử chấp nhận.

**“Có càng nhiều mock thì kiểm thử càng tốt.”** Test double hữu ích khi cần cô lập phụ thuộc, nhưng mock quá sâu vào thứ tự gọi hoặc chi tiết nội bộ làm kiểm thử dễ vỡ khi tái cấu trúc. Chỉ xác minh tương tác khi tương tác đó là một phần của hợp đồng cần kiểm tra.

**“Kiểm thử đạt là đủ, không cần xác định trường hợp biên.”** Một kiểm thử cho trường hợp thông thường không chứng minh được quy tắc ở ranh giới. Nhóm cần chủ động xem xét giá trị bằng, ngay dưới và ngay trên ngưỡng, dữ liệu rỗng hoặc không hợp lệ, cũng như cách xử lý lỗi phụ thuộc.

## 9. Tự kiểm tra mức độ hiểu

Trước khi chọn hoặc kết hợp các cách tiếp cận, hãy tự trả lời:

1. Nhóm đang cần phản hồi về thiết kế và hành vi của một đơn vị mã, hay cần thống nhất kết quả nghiệp vụ của cả tính năng?
2. Ai cần tham gia để làm rõ ví dụ: chỉ lập trình viên, hay cả chủ sản phẩm và kiểm thử viên?
3. Đầu ra sẽ là unit test, ví dụ hành vi dùng chung, hay tiêu chí/kiểm thử chấp nhận?
4. Các trường hợp ngay tại ranh giới và dữ liệu không hợp lệ đã được xác định chưa?
5. Kiểm thử nào nên chạy nhanh trong lúc lập trình, và kiểm thử nào cần chạy để xác nhận toàn bộ yêu cầu?

Nếu trả lời được các câu hỏi này, nhóm có thể dùng TDD để giữ chất lượng thiết kế và phản hồi kỹ thuật, BDD để thống nhất cách hiểu hành vi, và ATDD để xác định rõ thế nào là hoàn thành một yêu cầu. Ba cách tiếp cận hỗ trợ nhau khi mỗi cách được dùng đúng mục đích và đúng phạm vi.

