# Giữ nhánh chính có bộ kiểm thử đáng tin cậy

Nhánh chính (*main branch*) là điểm tích hợp chung của nhóm phát triển. Đây thường là nơi tập hợp những thay đổi đã được review, kiểm thử và sẵn sàng để các nhánh khác lấy về, phát hành hoặc triển khai. Nếu nhánh chính thường xuyên không build được, test lúc đạt lúc thất bại hoặc chứa thay đổi chưa được xác minh, cả nhóm sẽ mất một mốc ổn định để phối hợp.

Một nhánh chính đáng tin cậy cần có hai điều kiện: **mọi thay đổi đi vào nhánh đều được kiểm tra trên đúng phiên bản sẽ tích hợp**, và **bộ kiểm thử đủ ổn định để kết quả xanh có ý nghĩa**. Quy tắc này hỗ trợ trực tiếp cho Test-Driven Development (TDD). Lập trình viên có thể thực hiện Red–Green–Refactor trên nhánh công việc, sau đó dùng CI và review để xác nhận thay đổi không làm hỏng hành vi đã có trước khi hợp nhất.

Giữ main xanh không chỉ là bật một nút “required checks”. Đó là cách tổ chức nhánh, kiểm soát thay đổi, quản lý test data, xử lý flaky test, duy trì build tái lập và phản ứng nhanh khi pipeline thất bại.

## Nhánh chính có bộ kiểm thử đáng tin cậy nghĩa là gì?

Một nhánh chính đáng tin cậy thường đáp ứng các tiêu chí sau:

- Mã nguồn tại commit mới nhất có thể build bằng quy trình chuẩn của dự án.
- Những kiểm thử quan trọng chạy trên đúng commit hoặc merge candidate sẽ đi vào main.
- Các kiểm thử bắt buộc có kết quả ổn định và assertion có khả năng phát hiện lỗi thực tế.
- Thay đổi được review và có người chịu trách nhiệm.
- Test data, cấu hình và phụ thuộc được quản lý để kết quả không phụ thuộc máy cá nhân.
- Khi kiểm thử thất bại, nhóm biết ai xử lý và có cách khôi phục main nhanh chóng.
- Tính năng chưa hoàn tất có thể được tích hợp an toàn bằng feature flag hoặc cơ chế tương đương khi phù hợp.

“Main xanh” không có nghĩa mọi test trong toàn bộ hệ thống phải chạy trong vài phút hoặc mọi chức năng đều đã bật cho người dùng. Nó có nghĩa những kiểm tra được chọn làm điều kiện tích hợp đã đạt, còn các kiểm tra rộng hơn có lịch chạy và cơ chế xử lý rõ ràng.

| Tình trạng | Main có đáng tin cậy không? | Lý do |
|---|---|---|
| Build và required tests đạt trên commit được hợp nhất. | Có, nếu các kiểm tra đó đủ chất lượng và ổn định. | Có bằng chứng cho candidate đã tích hợp. |
| PR xanh nhưng main thay đổi sau đó và chưa kiểm tra lại merge result. | Chưa chắc. | Kết quả PR cũ không chứng minh tổ hợp mã mới vẫn đạt. |
| Test đỏ nhưng nhóm thường xuyên bấm rerun đến khi xanh. | Không. | Kết quả không ổn định và lỗi có thể bị che giấu. |
| Một test thất thường được tạm cách ly, có owner và hạn xử lý, còn test quan trọng khác vẫn được bảo vệ. | Có thể duy trì tạm thời, nhưng độ tin cậy bị giảm ở phạm vi đó. | Ngoại lệ được nhìn thấy và theo dõi, không bị xem như bằng chứng xanh. |
| Có test xanh nhưng assertion chỉ kiểm tra kết quả khác `null`. | Chưa đủ cơ sở. | Test có thể không phát hiện sai lệch quan trọng. |
| Main build được trên máy một lập trình viên nhưng không build từ clean checkout trong CI. | Không. | Quy trình build chưa tái lập. |

## Vì sao cần bảo vệ main branch?

Main thường được dùng làm cơ sở cho nhiều hoạt động: tạo release, triển khai môi trường, tạo nhánh tính năng, kiểm tra lỗi và đánh giá trạng thái dự án. Khi main không ổn định:

- Nhánh mới có thể bắt đầu từ một trạng thái đã lỗi.
- Lập trình viên khó phân biệt lỗi do thay đổi của mình hay lỗi có sẵn.
- CI tạo nhiều báo động giả, làm giảm sự chú ý với lỗi thật.
- Việc release phải chờ sửa các lỗi tích hợp không liên quan.
- Nhóm mất thời gian tìm commit gây lỗi và khôi phục môi trường.
- Các test bị bỏ qua hoặc assertion bị nới lỏng để hợp nhất nhanh, làm chất lượng suy giảm dần.

Một main branch ổn định rút ngắn vòng phản hồi. TDD giúp phát triển hành vi theo test; CI kiểm tra rằng những hành vi đó vẫn đúng khi thay đổi được kết hợp với toàn bộ mã hiện có.

## Quy tắc cơ bản để thay đổi đi vào main

Một chính sách tích hợp nên đơn giản, nhất quán và có thể tự động hóa. Các quy tắc phổ biến gồm:

1. Không push trực tiếp lên main đối với dự án làm việc qua pull request (PR) hoặc merge request (MR).
2. Mỗi thay đổi đi qua một nhánh công việc có phạm vi rõ và PR có mô tả hành vi.
3. CI phải build và chạy các kiểm thử bắt buộc trên đúng commit hoặc merge candidate.
4. Required checks phải đạt trước khi merge.
5. PR cần review theo quy định của nhóm, bao gồm kiểm tra thiết kế, test và rủi ro.
6. Thay đổi không hoàn chỉnh phải được giữ ở trạng thái an toàn, ví dụ ẩn sau feature flag.
7. Sau khi merge, main tiếp tục được theo dõi; lỗi trên main cần được ưu tiên xử lý.

Những quy tắc này có thể được thực hiện bằng branch protection, ruleset, merge queue hoặc chính sách tương đương của nền tảng Git. Tên tùy chọn khác nhau giữa GitHub, GitLab, Bitbucket và hệ thống nội bộ, nhưng mục tiêu không đổi: chỉ hợp nhất thay đổi có bằng chứng phù hợp.

## Chọn các kiểm thử làm điều kiện bắt buộc

Không phải mọi loại test đều phù hợp làm required check cho mỗi PR. Hãy chọn theo tốc độ phản hồi, độ ổn định và rủi ro mà test bảo vệ.

| Nhóm kiểm tra | Vai trò thường gặp trong PR | Ghi chú |
|---|---|---|
| Compile và build | Bắt buộc | Phát hiện lỗi biên dịch, dependency và đóng gói. |
| Unit test | Bắt buộc | Nhanh, cô lập và bảo vệ quy tắc nghiệp vụ. |
| Component/service test | Bắt buộc khi có giá trị và đủ ổn định | Kiểm tra phối hợp trong phạm vi một thành phần. |
| Integration test quan trọng | Bắt buộc hoặc chạy ở merge queue | Bảo vệ database, messaging, adapter hoặc ranh giới thật. |
| Static analysis và formatting | Thường bắt buộc | Giữ quy ước và phát hiện một số lỗi trước runtime. |
| Contract test | Bắt buộc khi thay đổi hợp đồng liên quan | Phát hiện không tương thích giữa consumer và provider. |
| End-to-end toàn hệ thống | Có thể chạy chọn lọc hoặc ở pipeline rộng hơn | Thường chậm, phụ thuộc môi trường và nhiều dịch vụ. |
| Stress, performance và security scan sâu | Thường ở pipeline chuyên biệt hoặc trước release | Chạy theo rủi ro và lịch, nhưng lỗi nghiêm trọng phải có chính sách chặn rõ. |

Một cách tổ chức là có **fast gate** cho phản hồi nhanh và **extended checks** cho kiểm tra rộng hơn. Fast gate thường gồm build, unit test, static checks và một tập integration test cốt lõi. Extended checks có thể chạy sau merge, theo lịch hoặc trước release. Nếu extended check phát hiện lỗi có thể làm main không an toàn, cần có quy trình tạo issue, dừng release hoặc revert phù hợp; không được coi nó là thông tin tùy chọn.

Đừng chọn test làm required chỉ vì nó tồn tại. Một test chậm, không ổn định hoặc không có assertion hữu ích có thể làm tắc tích hợp mà không tăng bảo vệ. Hãy cải thiện hoặc phân loại lại test theo chính sách minh bạch, đồng thời không hạ thấp yêu cầu chất lượng chỉ để pipeline xanh.

## Chạy kiểm thử trên đúng phiên bản sẽ được hợp nhất

Một lỗi thường gặp là CI kiểm tra commit trên nhánh PR, nhưng main đã thay đổi trong lúc PR chờ review. Khi đó, kết quả xanh của PR cũ không chứng minh rằng tổ hợp mới giữa PR và main sẽ build được.

Ví dụ:

1. Nhánh `feature/A` được kiểm tra trên main ở commit `M1` và đạt.
2. Một PR khác được merge, làm main chuyển sang `M2`.
3. `feature/A` vẫn xanh trên tổ hợp với `M1`, nhưng thay đổi ở `M2` có thể xung đột hoặc làm test thất bại.
4. Nếu merge ngay mà không kiểm tra tổ hợp với `M2`, main có thể bị hỏng.

Các cách giảm rủi ro:

- Yêu cầu nhánh PR cập nhật với main trước khi merge.
- Dùng merge queue hoặc merge train để kiểm tra merge candidate được xếp hàng.
- Chạy required checks trên merge result hoặc commit tổng hợp tương ứng.
- Khi main thay đổi, đánh dấu kết quả cũ là stale và yêu cầu chạy lại.

Merge queue hữu ích khi nhiều PR được hợp nhất liên tục. Nó có thể tạo một candidate gồm main hiện tại và PR đang chờ, chạy các required checks trên candidate đó rồi mới đưa vào main. Cách này giảm tình huống từng PR xanh riêng lẻ nhưng tổ hợp cuối cùng lại đỏ.

## Thiết lập branch protection và quy tắc merge

Branch protection hoặc ruleset là cơ chế của nền tảng Git để áp dụng chính sách lên main. Một cấu hình thường có:

- Chặn push trực tiếp hoặc giới hạn người được phép bypass.
- Yêu cầu PR/MR thay đổi main.
- Yêu cầu số lượng approval phù hợp.
- Yêu cầu các status checks được chỉ định phải đạt.
- Yêu cầu kết quả CI còn mới so với base branch.
- Chặn force push và xóa nhánh chính.
- Có thể yêu cầu code owner review cho khu vực nhạy cảm.
- Có thể yêu cầu merge queue hoặc lịch sử commit theo quy ước của dự án.

Không phải dự án nào cũng cần mọi tùy chọn. Ví dụ, yêu cầu hai approvals cho mọi thay đổi nhỏ có thể tạo nút thắt không cần thiết ở nhóm nhỏ. Hãy chọn chính sách tương xứng với rủi ro, quy mô và khả năng vận hành.

### Ví dụ chính sách cho một nhóm phát triển

| Quy tắc | Giá trị minh họa | Mục đích |
|---|---|---|
| Direct push | Tắt | Mọi thay đổi đi qua quy trình review và CI. |
| PR approval | Ít nhất một người review độc lập | Có thêm góc nhìn về hành vi và thiết kế. |
| Required checks | `build`, `unit-tests`, `core-integration-tests`, `static-analysis` | Chỉ hợp nhất khi các kiểm tra cốt lõi đạt. |
| Up-to-date check | Bật hoặc dùng merge queue | Kiểm tra trên nền main mới nhất. |
| Force push/delete | Tắt | Giữ lịch sử và điểm tích hợp ổn định. |
| Code owner | Bật cho module quan trọng | Đảm bảo người hiểu khu vực review thay đổi. |
| Bypass | Chỉ dành cho nhóm quản trị nhỏ, có ghi nhận | Xử lý sự cố có kiểm soát. |

Đây chỉ là ví dụ khởi đầu. Nhóm cần thống nhất danh sách required checks theo repository thực tế và kiểm tra rằng tên check ổn định. Nếu một job đổi tên nhưng ruleset vẫn yêu cầu tên cũ, PR có thể bị chặn dù pipeline mới đã chạy.

## Tổ chức CI để phản hồi nhanh và đáng tin cậy

CI nên chạy tự động khi có commit mới trên PR, khi cập nhật nhánh và sau khi hợp nhất. Một pipeline cơ bản có thể gồm:

```mermaid
flowchart TD
    A[Push commit lên nhánh công việc] --> B[Checkout đúng commit]
    B --> C[Khôi phục dependency theo lock/version]
    C --> D[Compile và kiểm tra định dạng]
    D --> E[Unit tests]
    E --> F[Integration tests cốt lõi]
    F --> G[Static analysis và đóng gói]
    G --> H{Required checks đều đạt?}
    H -->|Không| I[Chặn merge, lưu log và báo owner]
    H -->|Có| J[Review và merge candidate]
    J --> K[Kiểm tra lại trên merge result nếu cần]
    K --> L[Merge vào main]
    L --> M[Post-merge verification và theo dõi]
```

Các bước nên có kết quả riêng để dễ xác định lỗi nằm ở build, unit test, integration test hay static analysis. Tránh gom mọi thứ vào một lệnh dài không có log hoặc báo cáo rõ.

### Ví dụ lệnh build cho dự án Java/Gradle

Trong dự án dùng Gradle Wrapper, pipeline có thể chạy:

```bash
./gradlew clean check
```

`clean` giúp kiểm tra build từ trạng thái không phụ thuộc output cũ; `check` chạy các task kiểm tra được gắn vào lifecycle của dự án, thường bao gồm test và các plugin verification đã cấu hình. Trên Windows runner, có thể dùng `gradlew.bat clean check`.

Nếu dự án cần tách nhanh và chậm, có thể có task riêng như `test`, `integrationTest` hoặc `check`. Hãy xác nhận task nào thực sự chạy và báo cáo test nào được tạo; đừng giả định một lệnh `check` bao gồm integration test nếu build chưa cấu hình task đó.

### Giữ build tái lập

Kết quả CI cần phụ thuộc vào commit và cấu hình đã xác định, không phụ thuộc trạng thái ẩn của máy runner. Các thực hành quan trọng:

- Dùng wrapper và phiên bản JDK được quy định.
- Khóa hoặc cố định phiên bản dependency; dùng dependency lock khi phù hợp.
- Không tải artifact không kiểm soát từ URL thay đổi theo thời gian.
- Dùng container hoặc image runner có phiên bản được quản lý.
- Quản lý biến môi trường và secret bằng cơ chế CI, không commit vào repository.
- Cố định locale, timezone hoặc nguồn thời gian khi test cần tính xác định.
- Không để test phụ thuộc dữ liệu tồn tại sẵn trên runner.
- Có khả năng chạy lại cùng commit từ clean checkout.

Cache giúp tăng tốc nhưng không được trở thành điều kiện để build đúng. Nếu build chỉ đạt khi cache còn một artifact cũ, pipeline chưa tái lập. Cần có đường chạy clean để phát hiện dependency hoặc generated output bị thiếu.

## TDD trên nhánh công việc và tích hợp vào main

TDD thường diễn ra trên nhánh ngắn hạn thay vì commit trực tiếp vào main. Nhánh công việc cho phép lập trình viên thử Red–Green–Refactor, commit các bước có ý nghĩa và mở PR khi thay đổi đã sẵn sàng review.

Một luồng điển hình:

1. Cập nhật main mới nhất và tạo nhánh công việc có tên gắn với ticket hoặc hành vi.
2. Viết test mô tả hành vi mới hoặc lỗi cần sửa.
3. Chạy test và xác nhận Red vì hành vi chưa có hoặc đang sai.
4. Viết implementation tối thiểu để Green.
5. Refactor, chạy lại test và giữ assertion đủ mạnh.
6. Chạy các kiểm tra nhanh trước khi push.
7. Push nhánh và mở PR với mô tả hành vi, rủi ro và bằng chứng kiểm thử.
8. CI chạy trên commit/candidate; reviewer kiểm tra code và test.
9. Xử lý phản hồi bằng commit mới, để CI chạy lại trên phiên bản mới nhất.
10. Chỉ merge khi required checks và approvals đạt.
11. Xác nhận main sau merge vẫn xanh và theo dõi các kiểm tra sau hợp nhất.

```mermaid
flowchart TD
    A[Main xanh] --> B[Tạo nhánh ngắn hạn]
    B --> C[Red: viết test cho hành vi]
    C --> D[Green: triển khai tối thiểu]
    D --> E[Refactor và chạy test]
    E --> F[Push và mở PR]
    F --> G[CI + review]
    G --> H{Có lỗi hoặc góp ý?}
    H -->|Có| I[Sửa, bổ sung test và chạy lại]
    I --> G
    H -->|Không| J[Merge candidate được xác minh]
    J --> K[Main tiếp tục xanh]
```

Một PR nên nhỏ đủ để reviewer hiểu thay đổi và CI phản hồi nhanh. PR quá lớn thường làm khó việc tìm nguyên nhân khi test đỏ, tăng xung đột và kéo dài thời gian nhánh tồn tại.

## Tích hợp tính năng chưa hoàn tất mà không làm hỏng main

Đôi khi một tính năng cần nhiều PR hoặc nhiều tuần mới hoàn chỉnh. Giữ nhánh dài hạn chưa merge có thể gây xung đột lớn và làm nhánh chính chậm nhận các thay đổi khác. Một giải pháp là tích hợp mã theo từng bước nhưng giữ hành vi chưa sẵn sàng ở trạng thái tắt.

Các kỹ thuật thường dùng:

- **Feature flag:** bật/tắt hành vi qua cấu hình; mặc định an toàn cho người dùng chưa được chọn.
- **Branch by abstraction:** tạo ranh giới ổn định, thay thế implementation dần qua các bước nhỏ.
- **Dark launch:** triển khai phần xử lý nhưng chưa hiển thị kết quả hoặc chưa tạo tác dụng phụ cho người dùng.
- **Incremental schema change:** thay đổi database theo các bước tương thích ngược trước khi bỏ cấu trúc cũ.
- **Backward-compatible API:** thêm trường hoặc endpoint theo cách client cũ vẫn hoạt động trong giai đoạn chuyển tiếp.

Feature flag cần có owner, giá trị mặc định, cách quan sát và kế hoạch loại bỏ. Nếu flag bị bỏ quên, hệ thống tích lũy nhánh hành vi và tăng chi phí kiểm thử. Test nên bao phủ trạng thái flag quan trọng: tắt, bật và trường hợp cấu hình không hợp lệ nếu có.

Không nên merge mã chưa hoàn tất nếu nó làm main không build, phá hợp đồng hiện có hoặc tạo tác dụng phụ ngoài ý muốn. Tính năng có thể ẩn, nhưng nền tảng tích hợp vẫn phải an toàn.

## Giữ bộ kiểm thử đủ nhanh để nhóm không né tránh CI

Nếu mỗi thay đổi phải chờ hàng giờ mới biết test có đạt hay không, lập trình viên có thể trì hoãn push, giảm số lần tích hợp hoặc bỏ qua kiểm tra cục bộ. Điều đó làm nhánh dài hơn và tăng rủi ro.

Một số cách cải thiện thời gian phản hồi:

- Chạy unit test nhanh trước, integration test cốt lõi sau.
- Chia test theo module hoặc nhóm độc lập để chạy song song khi an toàn.
- Dùng dữ liệu nhỏ và fixture có chủ đích trong unit test.
- Tránh khởi động cả hệ thống cho một quy tắc thuần.
- Dùng test double ở ranh giới ngoài cho kiểm thử đơn vị, nhưng vẫn giữ integration test cần thiết.
- Chỉ chạy lại nhóm test liên quan khi đang phát triển, rồi chạy required suite trước merge.
- Tối ưu test chậm dựa trên thời gian đo được, không loại bỏ assertion có giá trị chỉ để giảm vài giây.

Tốc độ không được đánh đổi bằng việc bỏ qua những kiểm tra bảo vệ rủi ro cao. Mục tiêu là đặt test đúng cấp và loại bỏ chi phí không cần thiết.

## Quản lý flaky test mà không làm mất niềm tin vào main

Flaky test có lúc đạt, lúc thất bại trên cùng một commit và điều kiện gần như giống nhau. Nguyên nhân có thể là thời gian thực, số ngẫu nhiên, trạng thái dùng chung, thứ tự chạy, xử lý đồng thời, mạng hoặc dịch vụ ngoài.

Một test thất thường trong required gate tạo ra hai lựa chọn đều có hại nếu xử lý kém: chặn mọi PR dù mã đúng, hoặc cho phép merge sau khi rerun đến khi xanh dù chưa biết lỗi là gì.

Quy trình xử lý nên là:

1. Lưu log, seed, test name, commit, thời điểm, môi trường và thứ tự chạy của lần thất bại.
2. Xác định test có thất bại khi chạy riêng, trong suite hay chỉ khi chạy song song.
3. Tìm nguồn không xác định: clock, random, shared state, tài nguyên, network hoặc race condition.
4. Sửa nguyên nhân và thêm regression test có thể tái lập.
5. Chạy lại trong điều kiện CI thực tế trước khi đưa test trở lại required gate.

Nếu cần cách ly tạm thời để giải phóng pipeline, phải có issue theo dõi, người phụ trách, ngày xem xét lại và cách chạy riêng để không mất tín hiệu. Test bị cách ly không được tính như một kiểm tra đã đạt. Việc rerun có thể dùng để thu thập bằng chứng, nhưng một lần rerun xanh không chứng minh flakiness đã được sửa.

## Khi required check thất bại

Một quy trình rõ ràng giúp main không bị kẹt lâu và không khiến nhóm vội vàng bỏ qua lỗi.

| Tình huống | Hành động phù hợp |
|---|---|
| Test mới thất bại trên PR | Chặn merge; người tạo PR phân tích assertion và sửa mã hoặc test theo yêu cầu đã xác nhận. |
| Test cũ thất bại sau thay đổi | Xác định regression, cập nhật test nếu hợp đồng thay đổi có chủ đích hoặc sửa implementation. |
| CI lỗi hạ tầng | Ghi nhận lỗi runner/dịch vụ; xác nhận lại trên môi trường sạch; không thay expected để làm xanh. |
| Test flaky | Điều tra, lưu bằng chứng và xử lý theo chính sách cách ly tạm thời nếu cần. |
| Main đã bị merge một thay đổi gây lỗi | Dừng merge tiếp nếu cần; revert hoặc sửa khẩn cấp theo mức độ ảnh hưởng; chạy lại required suite. |
| Build/dependency bị hỏng | Xác định thay đổi cấu hình hoặc nguồn artifact; khôi phục phiên bản ổn định nếu cần. |

Khi main bị hỏng, ưu tiên khôi phục trạng thái có thể tích hợp. Với thay đổi nhỏ và nguyên nhân rõ, có thể sửa ngay bằng một commit có test. Với thay đổi lớn hoặc tác động rộng, revert thường giúp phục hồi nhanh rồi điều tra trên nhánh riêng. Không nên để nhiều PR tiếp tục hợp nhất trên nền main đã biết là không đáng tin.

## Vai trò của review và ownership

CI không thay thế code review. Test có thể đạt nhưng thay đổi vẫn có thiết kế khó bảo trì, thiếu xử lý bảo mật, không tương thích ngược hoặc không đáp ứng yêu cầu.

Reviewer nên xem xét:

- Test có mô tả hành vi và expected độc lập không?
- Có test cho lỗi, biên và các tác dụng phụ quan trọng không?
- Có thay đổi nào làm suy yếu assertion hoặc bỏ qua test cũ không?
- Test double có phù hợp ranh giới và không mô phỏng quá nhiều chi tiết nội bộ không?
- Test có phụ thuộc thứ tự, thời gian thực hoặc dữ liệu dùng chung không?
- Thay đổi API, schema hoặc cấu hình có tương thích với bên sử dụng không?
- Có cách tắt hoặc khôi phục tính năng nếu phát sinh lỗi sau merge không?

Code owner hoặc người phụ trách module giúp review những thay đổi ở khu vực có rủi ro cao. Tuy nhiên, ownership không nên trở thành một người duy nhất làm tắc mọi PR. Nhóm có thể chia sẻ hiểu biết qua tài liệu, pairing và nhiều reviewer đủ năng lực.

## Đo sức khỏe của bộ kiểm thử và main branch

Đừng chỉ nhìn tỷ lệ build xanh. Một bộ kiểm thử có thể xanh vì test không được phát hiện, assertion quá yếu hoặc nhiều test đã bị disable. Nên theo dõi một số chỉ số kết hợp với review định tính:

| Chỉ số | Điều nó cho biết | Cách sử dụng |
|---|---|---|
| Tỷ lệ required checks đạt lần đầu | Mức ổn định của pipeline. | Tìm nhóm test hoặc bước CI gây thất bại lặp lại. |
| Tỷ lệ flaky test | Mức nhiễu trong tín hiệu kiểm thử. | Ưu tiên sửa test có tần suất và tác động cao. |
| Thời gian CI trung vị và p95 | Thời gian phản hồi thường gặp và trường hợp chậm. | Tìm bottleneck và phân nhóm test. |
| Thời gian main bị đỏ | Mức gián đoạn khả năng tích hợp. | Cải thiện quy trình phản ứng và rollback. |
| Số test bị disable/quarantine | Phạm vi kiểm tra đang thiếu bằng chứng. | Theo dõi owner, lý do và thời hạn xử lý. |
| Tỷ lệ PR cần rerun | Mức phụ thuộc vào lần chạy lại. | Phân biệt lỗi môi trường với flaky test. |
| Thời gian từ PR mở đến merge | Độ dài vòng phản hồi tích hợp. | Xem xét PR quá lớn, queue hoặc review bottleneck. |

Các chỉ số không nên trở thành mục tiêu tối ưu riêng lẻ. Ví dụ, giảm thời gian CI bằng cách xóa integration test có thể làm pipeline nhanh hơn nhưng giảm độ tin cậy. Hãy đọc số liệu cùng với nguyên nhân, mức rủi ro và phản hồi của nhóm.

## Ví dụ chính sách tích hợp cho dự án Java dùng TDD

Giả sử một nhóm duy trì dịch vụ Java với Gradle, JUnit 5 và database. Một chính sách thực tế có thể như sau:

| Giai đoạn | Việc chạy | Điều kiện |
|---|---|---|
| Trước push | Unit test liên quan và formatting | Lập trình viên chạy cục bộ; lỗi phải được sửa trước khi mở PR. |
| Mỗi commit PR | Clean build, unit test, static analysis | Required checks. |
| Merge candidate | Integration test repository và API cốt lõi | Required qua merge queue. |
| Sau merge | Smoke test trên môi trường tích hợp | Theo dõi; lỗi nghiêm trọng kích hoạt quy trình khôi phục. |
| Hàng đêm | Full integration, contract và test dài | Tạo báo cáo, issue và chặn release nếu vi phạm tiêu chí đã thống nhất. |
| Trước release | Regression rộng, security/performance theo rủi ro | Release gate. |

Với một thay đổi quy tắc tính phí, luồng TDD có thể là:

1. Tạo nhánh từ main xanh.
2. Viết test JUnit xác nhận phí tại ngưỡng và trường hợp ngay dưới ngưỡng.
3. Xác nhận test Red vì implementation chưa hỗ trợ quy tắc mới.
4. Viết mã tối thiểu để Green.
5. Refactor và chạy toàn bộ unit test liên quan.
6. Mở PR, mô tả hành vi và các trường hợp đã kiểm tra.
7. CI chạy clean build, unit test và integration test trên merge candidate.
8. Reviewer kiểm tra assertion, thiết kế và tương thích.
9. Merge khi required checks đạt và main mới tiếp tục xanh.

Quy trình này làm cho bằng chứng kiểm thử đi cùng thay đổi từ lúc viết mã đến khi tích hợp, thay vì chỉ dựa vào lời xác nhận “máy tôi chạy được”.

## Khi nào cần merge queue hoặc merge train?

Nếu PR ít và main thay đổi không thường xuyên, yêu cầu cập nhật branch và chạy lại CI có thể đủ. Khi nhiều PR được merge liên tục, merge queue giúp giảm xung đột giữa các candidate.

Nên cân nhắc merge queue khi:

- Nhiều PR thường cùng chờ merge.
- PR xanh riêng nhưng thỉnh thoảng làm main đỏ sau khi hợp nhất.
- Việc cập nhật branch thủ công tốn thời gian.
- Nhóm cần xác nhận tổ hợp giữa nhiều PR đang xếp hàng.
- Có thể duy trì pipeline đủ nhanh cho merge candidate.

Merge queue không sửa được test flaky, build không tái lập hoặc assertion yếu. Nó chỉ giúp kiểm tra tổ hợp mã theo một quy trình tích hợp có kiểm soát. Nếu required checks không đáng tin, queue sẽ xếp hàng các kết quả không đáng tin.

## Checklist bảo vệ main branch

- [ ] Main có branch protection hoặc quy tắc tương đương.
- [ ] Thay đổi thông thường đi qua PR/MR và review.
- [ ] Required checks được chọn rõ, có owner và chạy trên đúng commit/merge candidate.
- [ ] CI build từ checkout sạch với phiên bản JDK, build tool và dependency được kiểm soát.
- [ ] Test data và tài nguyên được cô lập; test không phụ thuộc trạng thái máy cá nhân.
- [ ] Unit test và integration test cốt lõi phản hồi trong thời gian phù hợp.
- [ ] Test flaky được điều tra, có owner và thời hạn nếu phải cách ly.
- [ ] Không dùng rerun hoặc disable test như cách che lỗi kéo dài.
- [ ] Thay đổi tính năng chưa hoàn tất được ẩn hoặc tích hợp theo cách tương thích.
- [ ] Main được kiểm tra lại sau merge và có quy trình phản ứng khi bị đỏ.
- [ ] Reviewer xem xét chất lượng assertion, dữ liệu, lỗi và khả năng bảo trì.
- [ ] Các chỉ số pipeline được dùng để cải thiện chất lượng, không để chạy theo con số đơn lẻ.

## Những sai lầm thường gặp

- **Cho phép push trực tiếp lên main:** bỏ qua review và required checks. Bảo vệ nhánh để mọi thay đổi đi qua quy trình tích hợp.
- **Chỉ chạy CI trên nhánh PR cũ:** main có thể đã thay đổi trước lúc merge. Kiểm tra merge result hoặc dùng merge queue.
- **Bật quá nhiều required checks không ổn định:** PR bị chặn bởi tín hiệu nhiễu. Cải thiện test và phân tầng gate theo rủi ro.
- **Chạy quá ít test để pipeline nhanh:** lỗi tích hợp có thể lọt vào main. Giữ tập test cốt lõi đủ bảo vệ và chạy kiểm tra rộng hơn ở giai đoạn phù hợp.
- **Rerun đến khi xanh:** che giấu flaky test và làm sai lệch bằng chứng. Lưu log và điều tra nguyên nhân.
- **Disable test không có owner:** mất bảo vệ mà không ai chịu trách nhiệm khôi phục. Dùng quy trình quarantine có thời hạn.
- **Dựa vào cache hoặc máy cá nhân:** build không tái lập từ clean checkout. Cố định môi trường và dependency.
- **Merge tính năng dở dang đang bật:** người dùng có thể thấy luồng chưa hoàn chỉnh. Dùng feature flag hoặc tích hợp theo bước tương thích.
- **Coi review là hình thức:** CI xanh không phát hiện mọi vấn đề thiết kế hoặc yêu cầu. Review cả hành vi và test.
- **Không có quy trình khi main đỏ:** nhiều thay đổi tiếp tục chồng lên nền lỗi. Ưu tiên khôi phục main rồi mới tiếp tục tích hợp.
- **Đo thành công chỉ bằng tỷ lệ xanh:** test yếu hoặc bị bỏ qua vẫn có thể tạo màu xanh. Đánh giá chất lượng assertion, độ bao phủ hành vi và flakiness.

Giữ nhánh chính có bộ kiểm thử đáng tin cậy là trách nhiệm chung của nhóm. TDD tạo ra các kiểm thử mô tả hành vi trong lúc phát triển; review và CI xác nhận thay đổi trên đúng phiên bản tích hợp; branch protection giữ những quy tắc đó nhất quán. Khi test ổn định, build tái lập, PR có phạm vi nhỏ và main được khôi phục nhanh nếu có lỗi, nhánh chính trở thành nền tảng đáng tin để cả nhóm tiếp tục phát triển và phát hành phần mềm.
